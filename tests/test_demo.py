import json
from pathlib import Path

import pytest

from qcompare.compare import compare
from qcompare.models import Integrity, Severity, Verdict
from qcompare.render import to_html, to_markdown

ROOT = Path(__file__).resolve().parent.parent
PAPER = ROOT / "fixtures" / "demo_paper.txt"
LIBRARY = ROOT / "fixtures" / "demo_library"


@pytest.fixture(scope="module")
def ledger():
    return compare(PAPER, LIBRARY, engine="lexical")


def find(ledger, prefix: str):
    matches = [f for f in ledger.findings if f.claim.text.startswith(prefix)]
    assert len(matches) == 1, f"expected one claim starting with {prefix!r}"
    return matches[0]


def test_demo_uses_all_four_sources(ledger):
    assert {a.id for a in ledger.anchors} == {
        "src-trainability",
        "src-initialization",
        "src-noise",
        "src-grover",
    }


def test_demo_covers_every_verdict(ledger):
    seen = {f.verdict for f in ledger.findings}
    assert seen == {
        Verdict.SUPPORTED,
        Verdict.PARTIALLY_SUPPORTED,
        Verdict.CONTRADICTED,
        Verdict.UNVERIFIABLE,
        Verdict.NEEDS_SOURCE,
    }


def test_supported_claim(ledger):
    finding = find(ledger, "Barren plateaus are regions")
    assert finding.verdict is Verdict.SUPPORTED
    assert finding.integrity is Integrity.VERIFIED


def test_wrong_scaling_is_contradicted(ledger):
    finding = find(ledger, "Previous work reports that gradient variance decays linearly")
    assert finding.verdict is Verdict.CONTRADICTED
    assert finding.severity is Severity.ERROR


def test_wrong_direction_is_contradicted(ledger):
    finding = find(ledger, "Gradient variance increases")
    assert finding.verdict is Verdict.CONTRADICTED


def test_cited_paper_that_is_silent_is_misused(ledger):
    finding = find(ledger, "Our optimizer reaches 99% accuracy")
    assert finding.verdict is Verdict.UNVERIFIABLE
    assert finding.integrity is Integrity.MISUSED


def test_missing_reference_number_is_an_error(ledger):
    finding = find(ledger, "Further work should test")
    assert finding.integrity is Integrity.NOT_FOUND
    assert finding.severity is Severity.ERROR


def test_no_source_claim(ledger):
    finding = find(ledger, "The circuit uses 12 qubits")
    assert finding.verdict is Verdict.NEEDS_SOURCE


def test_references_resolved(ledger):
    resolved = {r.index: r.source_id for r in ledger.references}
    assert resolved[1] == "src-trainability"
    assert resolved[3] == "src-noise"
    assert resolved[5] is None


def test_synthetic_corpus_is_flagged(ledger):
    assert any("synthetic" in warning.lower() for warning in ledger.warnings)


def test_every_error_has_a_fix_and_a_quote(ledger):
    for finding in ledger.findings:
        assert finding.fix, finding.claim.text
        if finding.verdict is Verdict.CONTRADICTED:
            assert finding.evidence, finding.claim.text
            assert finding.evidence[0].quote
        if finding.integrity is Integrity.NOT_FOUND:
            assert "reference list" in finding.fix.lower()


def test_report_is_reproducible(ledger):
    again = compare(PAPER, LIBRARY, engine="lexical")
    assert again.to_dict() == ledger.to_dict()
    assert again.report_id == ledger.report_id


def test_json_is_serialisable(ledger):
    payload = json.dumps(ledger.to_dict())
    assert '"reportId"' in payload


def test_markdown_and_html_render(ledger):
    markdown = to_markdown(ledger)
    assert "| # | Claim |" in markdown
    assert "Anchor set" in markdown
    html = to_html(ledger)
    assert "Comparison report" in html
    assert "class=\"pill\"" in html
