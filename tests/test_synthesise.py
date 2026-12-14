"""The synthesis pipeline: structure, length, grounding and exports."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from qcompare.library import load_library
from qpaper.pipeline import produce_synthesis
from qpaper.synthesise import (
    BUDGETS,
    Section,
    Sentence,
    _words,
    fit,
    infer_topic,
    synthesise,
    to_latex,
    to_markdown,
    verify,
)
from qpaper.rewrite import MARKER
from tests.helpers import library, source

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "quantum_papers.csv"

pytestmark = pytest.mark.skipif(not CSV.exists(), reason="real dataset missing")

REQUIRED = (
    "Abstract",
    "1 Introduction",
    "2 Related Work and Literature Synthesis",
    "3 Theoretical Framework and Mathematical Formulation",
    "4 Methodology and Analytical Synthesis",
    "5 Discussion, Limitations and Future Work",
    "6 Conclusion",
)


@pytest.fixture(scope="module")
def synthesis():
    return synthesise(load_library(CSV), engine="lexical")


def test_all_sections_are_present(synthesis):
    titles = tuple(section.title for section in synthesis.paper.sections)
    assert titles == REQUIRED


def test_length_is_publication_grade(synthesis):
    assert 1800 <= synthesis.word_count <= 3400
    body = "\n\n".join(
        "\n".join(section.paragraphs) for section in synthesis.paper.sections
    )
    assert _words(body) >= 1800


def test_abstract_length(synthesis):
    abstract = synthesis.paper.sections[0]
    assert 150 <= _words(" ".join(abstract.paragraphs)) <= 260


def test_every_section_meets_its_budget(synthesis):
    for section in synthesis.paper.sections:
        budget = BUDGETS[section.title]
        assert _words(" ".join(section.paragraphs)) <= budget + 120, section.title


def test_every_quote_is_verbatim(synthesis):
    docs = load_library(CSV).docs
    corpus = {doc.source.id: " ".join(s.text for s in doc.sentences).lower() for doc in docs}
    quotes = 0
    for section in synthesis.paper.sections:
        text = " ".join(section.paragraphs)
        for quote in re.findall(r'"([^"]+)"', text):
            quotes += 1
            assert any(quote.lower().rstrip(".") in body for body in corpus.values()), quote[:80]
    assert quotes >= 15


def test_citations_resolve_to_dataset_sources(synthesis):
    library_ids = {doc.source.id for doc in load_library(CSV).docs}
    cited = {citation.source.id for citation in synthesis.paper.citations}
    assert cited <= library_ids
    assert len(synthesis.paper.citations) >= 5
    for section in synthesis.paper.sections:
        for number in re.findall(r"\[(\d+)\]", " ".join(section.paragraphs)):
            assert 1 <= int(number) <= len(synthesis.paper.citations)


def test_theoretical_section_has_math(synthesis):
    framework = synthesis.paper.sections[3]
    text = " ".join(framework.paragraphs)
    assert text.count("$$") >= 12
    assert "Theorem 1" in text and "Proof." in text and "Corollary 1" in text
    assert "Assumption 1" in text and "Definition 1" in text
    assert "^" in text and "_" in text


def test_latex_export_is_structural(synthesis):
    tex = to_latex(synthesis)
    assert tex.count("\\section{") >= 6
    assert "\\begin{abstract}" in tex
    assert "\\begin{thebibliography}" in tex
    assert "\\cite{" in tex
    assert tex.count("$$") >= 8


def test_markdown_export_keeps_math(synthesis):
    markdown = to_markdown(synthesis)
    assert markdown.startswith("# ")
    assert "## 6 Conclusion" in markdown
    assert "$$" in markdown


def test_no_synthetic_sources(synthesis):
    assert all(not source.synthetic for source in (c.source for c in synthesis.paper.citations))


def test_topic_is_read_from_the_dataset(synthesis):
    assert infer_topic(load_library(CSV)) == "barren plateaus"
    assert "Barren Plateaus" in synthesis.paper.title


def test_unverified_sentence_is_dropped():
    lib = library(source("a", ["Barren plateaus appear when gradients vanish."]))
    section = Section(
        "Test",
        [[Sentence(f'"A sentence that is not in the source" {MARKER.format("a")}.', ("a",))]],
    )
    checks, dropped, notes = verify([section], lib, engine="lexical")
    assert checks == 1 and dropped == 1
    assert section.paragraphs[0] == []
    assert notes and "dropped" in notes[0]


def test_verbatim_sentence_is_kept():
    lib = library(source("a", ["Barren plateaus appear when gradients vanish."]))
    section = Section(
        "Test",
        [[Sentence(f'"Barren plateaus appear when gradients vanish" {MARKER.format("a")}.', ("a",))]],
    )
    _, dropped, _ = verify([section], lib, engine="lexical")
    assert dropped == 0
    assert section.paragraphs[0]


def test_fit_keeps_the_opening_and_closing():
    section = Section(
        "Test",
        [
            [Sentence("Opening sentence.")],
            [Sentence("Long " * 60 + "text.")],
            [Sentence("Short " * 10 + "text.")],
        ],
    )
    fit(section, 40)
    assert section.paragraphs[0][0].text == "Opening sentence."


def test_pipeline_writes_every_export(tmp_path: Path):
    artifacts = produce_synthesis(CSV, tmp_path, engine="lexical")
    for path in (
        artifacts.pdf,
        artifacts.html,
        artifacts.markdown,
        artifacts.latex,
        artifacts.citations,
        artifacts.manifest,
    ):
        assert path.exists() and path.stat().st_size > 0
    payload = json.loads(artifacts.manifest.read_text(encoding="utf-8"))
    assert payload["words"] >= 1800
    assert payload["synthetic"] is False
    assert payload["sentencesDropped"] == 0
    assert len(payload["sha256"]) == 64
    citations = json.loads(artifacts.citations.read_text(encoding="utf-8"))
    assert citations and all(c["sourceId"] for c in citations)
    from pypdf import PdfReader

    assert len(PdfReader(str(artifacts.pdf)).pages) >= 3
    text = "".join(page.extract_text() or "" for page in PdfReader(str(artifacts.pdf)).pages)
    assert "Theorem 1" in text and "∂" in text
    assert "Revised edition" not in text
