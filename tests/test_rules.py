import pytest

from qcompare.compare import compare_document as _compare_document
from qcompare.models import Finding, Integrity, Severity, Verdict
from tests.helpers import library, paper, source


def compare_document(paper, library, **kwargs):
    """These tests pin the rule engine, so they use word matching on purpose."""
    return _compare_document(paper, library, engine="lexical", **kwargs)

EXPONENTIAL = "The variance of parameter gradients decays exponentially with circuit depth."
FIDELITY = "Under a depolarizing noise model the measured fidelity is 0.72 after 8 layers."
GROVER = "Grover search gives a quadratic speedup over classical unstructured search."


def finding_for(
    claim: str,
    sentences: list[str],
    tier: str = "peer_reviewed",
    extra: tuple[dict, ...] = (),
    cited: tuple[str, ...] = ("a",),
) -> Finding:
    ledger = compare_document(paper(claim, cited=cited), library(source("a", sentences, tier=tier), *extra))
    assert len(ledger.findings) == 1
    return ledger.findings[0]


def test_supported_when_claim_matches_source():
    finding = finding_for(EXPONENTIAL.replace(".", " [1]."), [EXPONENTIAL])
    assert finding.verdict is Verdict.SUPPORTED
    assert finding.severity is Severity.NONE
    assert finding.integrity is Integrity.VERIFIED


def test_partially_supported_when_source_has_a_condition():
    sentence = "Depth-aware initialization keeps the mean gradient magnitude close to its initial value in the shallow regime."
    claim = "Depth-aware initialization keeps the mean gradient magnitude informative in the shallow regime [1]."
    finding = finding_for(claim, [sentence])
    assert finding.verdict is Verdict.PARTIALLY_SUPPORTED
    assert finding.severity is Severity.RISK


def test_contradicted_on_wrong_scaling():
    claim = "The variance of parameter gradients decays linearly with circuit depth [1]."
    finding = finding_for(claim, [EXPONENTIAL])
    assert finding.verdict is Verdict.CONTRADICTED
    assert finding.severity is Severity.ERROR
    assert "scaling" in finding.reason


def test_contradicted_on_wrong_direction():
    sentence = "The gradient variance decreases for global cost functions."
    claim = "The gradient variance increases with circuit depth for global cost functions [1]."
    finding = finding_for(claim, [sentence])
    assert finding.verdict is Verdict.CONTRADICTED
    assert "direction" in finding.reason


def test_contradicted_on_wrong_number():
    claim = "Under this model the measured fidelity is 0.99 after 8 layers [1]."
    finding = finding_for(claim, [FIDELITY])
    assert finding.verdict is Verdict.CONTRADICTED
    assert "number" in finding.reason


def test_matching_sentence_with_several_numbers_is_not_a_conflict():
    sentence = "The mean gradient magnitude falls by three orders of magnitude between depth 4 and depth 12."
    claim = "The mean gradient magnitude falls by three orders of magnitude between depth 4 and depth 12 [1]."
    finding = finding_for(claim, [sentence])
    assert finding.verdict is Verdict.SUPPORTED
    assert finding.integrity is Integrity.VERIFIED


def test_needs_source_when_nothing_matches():
    claim = "The circuit uses 12 qubits and 40 layers."
    finding = finding_for(claim, [GROVER], cited=())
    assert finding.verdict is Verdict.NEEDS_SOURCE
    assert finding.severity is Severity.GAP
    assert finding.integrity is Integrity.NO_CITATION


def test_unverifiable_and_misused_when_cited_paper_is_silent():
    claim = "Our optimizer reaches 99% accuracy on the benchmark [1]."
    finding = finding_for(claim, [GROVER])
    assert finding.verdict is Verdict.UNVERIFIABLE
    assert finding.integrity is Integrity.MISUSED
    assert finding.severity is Severity.ERROR


def test_not_found_when_citation_number_is_missing():
    claim = "Quantum advantage in chemistry has already been demonstrated on near-term hardware [9]."
    finding = finding_for(claim, [GROVER])
    assert finding.integrity is Integrity.NOT_FOUND
    assert finding.severity is Severity.ERROR


def test_preprint_conflict_is_only_partial():
    claim = "Under this model the measured fidelity is 0.99 after 8 layers."
    finding = finding_for(claim, [FIDELITY], tier="preprint", cited=())
    assert finding.verdict is Verdict.PARTIALLY_SUPPORTED
    assert finding.severity is Severity.RISK
    assert "preprint" in finding.reason


def test_conflict_flag_when_sources_disagree():
    claim = "Under this model the measured fidelity is 0.72 after 8 layers [1]."
    other = source("b", ["Under this model the measured fidelity is 0.99 after 8 layers."])
    finding = finding_for(claim, [FIDELITY], extra=(other,))
    assert finding.verdict is Verdict.CONTRADICTED
    assert finding.conflict is True
    assert finding.integrity is Integrity.VERIFIED


def test_supported_without_citation_is_a_gap():
    finding = finding_for(EXPONENTIAL.replace(".", "."), [EXPONENTIAL], cited=())
    assert finding.verdict is Verdict.SUPPORTED
    assert finding.integrity is Integrity.NO_CITATION
    assert finding.severity is Severity.GAP
    assert "citation" in finding.fix.lower()


def test_every_quote_is_a_verbatim_source_sentence():
    finding = finding_for(EXPONENTIAL.replace(".", " [1]."), [EXPONENTIAL, GROVER])
    assert finding.evidence
    quote = finding.evidence[0].quote
    assert quote in {EXPONENTIAL, GROVER}


def test_errors_sort_before_risks_and_gaps():
    body = (
        "1 Introduction\n"
        "The circuit uses 12 qubits and 40 layers.\n"
        "The variance of parameter gradients decays linearly with circuit depth [1].\n"
        "\nReferences\n"
        '[1] A. Demo, "Anchor paper a," 2023.\n'
    )
    from qcompare.parse import parse_text

    ledger = compare_document(parse_text(body), library(source("a", [EXPONENTIAL])))
    assert [f.severity for f in ledger.findings] == [Severity.ERROR, Severity.GAP]


def test_compare_is_deterministic():
    text = paper("The variance of parameter gradients decays linearly with circuit depth [1].")
    lib = library(source("a", [EXPONENTIAL]))
    first = compare_document(text, lib).to_dict()
    second = compare_document(text, lib).to_dict()
    assert first == second


def test_report_id_changes_with_rule_version():
    ledger = compare_document(paper(EXPONENTIAL.replace(".", " [1].")), library(source("a", [EXPONENTIAL])))
    baseline = ledger.report_id
    ledger.rule_version = "9.9.9"
    assert ledger.report_id != baseline


def test_top_k_must_be_positive():
    with pytest.raises(ValueError):
        compare_document(paper(EXPONENTIAL), library(source("a", [EXPONENTIAL])), top_k=0)
