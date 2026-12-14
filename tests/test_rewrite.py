from pathlib import Path

from qcompare.compare import compare_document
from qcompare.library import load_library
from qcompare.parse import load_document
from qpaper.rewrite import rewrite_paper

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = load_library(ROOT / "fixtures" / "demo_library")
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"
TEXT_PAPER = ROOT / "fixtures" / "demo_paper.txt"


def build(path: Path):
    parsed = load_document(path)
    ledger = compare_document(parsed, LIBRARY, engine="lexical")
    return ledger, rewrite_paper(parsed, ledger, LIBRARY)


def test_styled_paper_citations_are_numbered_in_order():
    _, paper = build(STYLED)
    assert [c.number for c in paper.citations] == [1, 2, 3]
    assert paper.inline_order == (1, 2, 3)
    assert {c.source.id for c in paper.citations} == {
        "src-trainability",
        "src-initialization",
        "src-noise",
    }


def test_contradicted_claim_is_replaced_with_the_source_statement():
    _, paper = build(STYLED)
    text = paper.plain_text()
    assert "decays linearly" not in text
    assert "decays exponentially with circuit depth" in text


def test_change_log_records_the_replacement():
    _, paper = build(STYLED)
    replacements = [change for change in paper.changes if change.action == "replace"]
    assert len(replacements) == 1
    change = replacements[0]
    assert "linearly" in change.before
    assert "exponentially" in change.after
    assert change.source_id == "src-trainability"


def test_no_placeholder_markers_remain():
    _, paper = build(STYLED)
    text = paper.plain_text()
    assert "\u0000" not in text
    assert "cite:" not in text


def test_title_appears_once():
    _, paper = build(STYLED)
    assert paper.plain_text().count(paper.title) == 1


def test_unresolved_citation_is_removed_with_a_warning():
    _, paper = build(TEXT_PAPER)
    assert any("[5]" in warning for warning in paper.warnings)
    assert "Quantum advantage in chemistry has already been demonstrated on near-term hardware." in paper.plain_text()


def test_text_paper_keeps_four_sources():
    _, paper = build(TEXT_PAPER)
    ids = [c.source.id for c in paper.citations]
    assert len(ids) == 4
    assert "src-grover" in ids
    assert ids[0] == "src-trainability"


def test_misused_citation_is_replaced_not_duplicated():
    from qcompare.compare import compare_document as compare
    from tests.helpers import library, paper, source

    lib = library(
        source("a", ["Grover search gives a quadratic speedup over classical unstructured search."]),
        source(
            "b",
            ["Depth-aware initialization keeps the mean gradient magnitude large in the shallow regime."],
        ),
    )
    text = paper(
        "Depth-aware initialization keeps the mean gradient magnitude large in the shallow regime [1]."
    )
    rewritten = rewrite_paper(text, compare(text, lib, engine="lexical"), lib)
    body = rewritten.plain_text()
    assert body.count("[") == 1
    assert rewritten.citations[0].source.id == "b"


def test_sections_keep_their_titles():
    _, paper = build(STYLED)
    titles = [section.title for section in paper.sections]
    assert "Abstract" in titles
    assert "References" not in titles
    assert "Body" not in titles
