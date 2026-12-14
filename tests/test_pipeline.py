import csv
import json
from pathlib import Path

from qpaper.pipeline import produce_paper, summary_lines

ROOT = Path(__file__).resolve().parent.parent
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"
TEXT_PAPER = ROOT / "fixtures" / "demo_paper.txt"
LIBRARY = ROOT / "fixtures" / "demo_library"


def test_all_artefacts_are_written(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    for path in (
        artifacts.pdf,
        artifacts.html,
        artifacts.markdown,
        artifacts.citations,
        artifacts.changelog,
        artifacts.lint,
    ):
        assert path.exists(), path
        assert path.stat().st_size > 0


def test_lint_gate_is_clean(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    payload = json.loads(artifacts.lint.read_text(encoding="utf-8"))
    assert payload["errors"] == 0
    assert artifacts.clean


def test_citation_records_carry_links(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    citations = json.loads(artifacts.citations.read_text(encoding="utf-8"))
    assert len(citations) == 3
    first = citations[0]
    assert first["number"] == 1
    assert first["ieee"].startswith("A. Demo and B. Sample,")
    assert first["url"].startswith("https://doi.org/")
    arxiv_entry = next(c for c in citations if c["domain"] == "arxiv.org")
    assert arxiv_entry["pageUrl"].endswith("#page=2")


def test_changelog_has_the_edit(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    with artifacts.changelog.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["action"] == "replace"
    assert rows[0]["source_id"] == "src-trainability"


def test_markdown_export(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    text = artifacts.markdown.read_text(encoding="utf-8")
    assert text.startswith("# ")
    assert "## References" in text
    assert "doi: 10.5555/demo.2022.003" in text


def test_summary_mentions_typography_and_edits(tmp_path: Path):
    artifacts = produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")
    lines = summary_lines(artifacts)
    assert any("Typography:" in line for line in lines)
    assert any("replace 1" in line for line in lines)


def test_txt_paper_passes_lint_with_a_preprint_warning(tmp_path: Path):
    artifacts = produce_paper(TEXT_PAPER, LIBRARY, tmp_path, engine="lexical")
    assert artifacts.clean
    codes = {issue.code for issue in artifacts.issues}
    assert "tier" in codes
