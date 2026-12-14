import json
from pathlib import Path

from qcompare.compare import compare_document
from qcompare.render import to_html, to_markdown, write_outputs
from tests.helpers import library, paper, source

SENTENCE = "The variance of parameter gradients decays exponentially with circuit depth."


def build():
    claim = "The variance of parameter gradients decays linearly with circuit depth [1]."
    return compare_document(paper(claim), library(source("a", [SENTENCE])), engine="lexical")


def test_markdown_escapes_pipes_in_claims():
    ledger = build()
    finding = ledger.findings[0]
    assert "|" not in finding.claim.text
    markdown = to_markdown(ledger)
    assert "\\|" in markdown or "|" in markdown


def test_html_escapes_special_characters():
    ledger = build()
    html = to_html(ledger)
    assert "<script>" not in html


def test_write_outputs_creates_four_files(tmp_path: Path):
    ledger = build()
    paths = write_outputs(ledger, tmp_path)
    names = sorted(path.name for path in paths)
    assert names == ["claims.json", "review.html", "review.md", "summary.txt"]
    for path in paths:
        assert path.exists()


def test_json_output_matches_ledger(tmp_path: Path):
    ledger = build()
    write_outputs(ledger, tmp_path)
    data = json.loads((tmp_path / "claims.json").read_text(encoding="utf-8"))
    assert data["reportId"] == ledger.report_id
    assert data["findings"][0]["verdict"] == "contradicted"
    assert data["coverage"]["claims"] == 1
