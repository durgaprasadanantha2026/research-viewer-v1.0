"""Semantic verification: paraphrase, extrapolation, contradiction.

These tests need the NLI model. If it cannot load, they skip with the reason.
"""

from __future__ import annotations

import pytest

from qcompare.compare import compare_document
from qcompare.models import Tier, Verdict
from qcompare.semantic import (
    ENTAIL_THRESHOLD,
    SemanticEngine,
    SemanticHit,
    SemanticUnavailable,
    decide_semantic,
    goes_beyond,
)
from tests.helpers import library, paper, source

pytestmark = pytest.mark.semantic

BARren = (
    "Barren plateaus are regions where the variance of parameter gradients "
    "decays exponentially with circuit depth."
)
SHALLOW = (
    "Depth-aware initialization improves the mean gradient magnitude by about "
    "20% in the shallow regime."
)


@pytest.fixture(scope="module")
def engine():
    try:
        return SemanticEngine()
    except SemanticUnavailable as exc:  # pragma: no cover - depends on the machine
        pytest.skip(f"semantic model unavailable: {exc}")


def run(engine, claim: str, sentences: list[str], tier: str = "peer_reviewed"):
    lib = library(source("a", sentences, tier=tier))
    return compare_document(
        paper(claim, cited=("a",)), lib, engine="semantic", semantic_engine=engine
    )


def test_strong_paraphrase_is_supported(engine):
    """Different words, same meaning: supported, with the exact quote."""
    ledger = run(
        engine,
        "Gradient variance shrinks exponentially as the circuit gets deeper, "
        "which is called a barren plateau [1].",
        [BARren],
    )
    finding = ledger.findings[0]
    assert finding.verdict is Verdict.SUPPORTED, finding.reason
    assert finding.entailment >= ENTAIL_THRESHOLD
    assert finding.evidence
    assert finding.evidence[0].quote == BARren
    assert finding.engine == "semantic"


def test_unsupported_extrapolation_is_unverifiable(engine):
    """The source says 'shallow regime'; the claim says 'every depth'."""
    ledger = run(
        engine,
        "Depth-aware initialization removes barren plateaus at every circuit depth [1].",
        [SHALLOW],
    )
    finding = ledger.findings[0]
    assert finding.verdict is Verdict.UNVERIFIABLE, finding.reason
    assert finding.verdict is not Verdict.SUPPORTED


def test_direct_contradiction_is_contradicted(engine):
    """The source says the variance decays; the claim says it grows."""
    ledger = run(
        engine,
        "The variance of parameter gradients grows exponentially with circuit depth [1].",
        ["The variance of parameter gradients decays exponentially with circuit depth."],
    )
    finding = ledger.findings[0]
    assert finding.verdict is Verdict.CONTRADICTED, finding.reason
    assert finding.severity.value == "error"


def test_loose_match_below_threshold_is_unverifiable(engine):
    """A related but different topic must not become supported."""
    ledger = run(
        engine,
        "Variational circuits are the standard tool for quantum chemistry [1].",
        [BARren],
    )
    finding = ledger.findings[0]
    assert finding.verdict is Verdict.UNVERIFIABLE, finding.reason
    assert finding.entailment < ENTAIL_THRESHOLD


def test_citation_marker_does_not_break_support(engine):
    """A trailing [1] once pushed a verbatim claim to 'neutral'."""
    ledger = run(engine, f"{BARren.rstrip('.')} [1].", [BARren])
    finding = ledger.findings[0]
    assert finding.verdict is Verdict.SUPPORTED, finding.reason
    assert finding.evidence[0].quote == BARren


def test_exact_copy_beats_a_stray_contradiction():
    """One noisy passage must not turn an exact copy into 'Contradicted'."""
    quote = "Structured ansaetze operate in a sub-maximal entanglement regime."
    claim = paper(f"{quote.rstrip('.')} [1].").claims[0]
    hits = [
        SemanticHit("a", "A", Tier.PEER_REVIEWED, "1 Introduction", 1, quote, 0.99, 0.98, 0.98, 0.01),
        SemanticHit("a", "A", Tier.PEER_REVIEWED, "1 Introduction", 1, quote, 0.99, 0.02, 0.01, 0.97),
    ]
    finding = decide_semantic(claim, hits, {1: "a"}, {1}, {})
    assert finding.verdict is Verdict.SUPPORTED
    assert finding.entailment == 1.0


def test_borderline_score_never_becomes_supported():
    """A 0.5 entailment is not support, even with no rule conflict."""
    claim = paper("Barren plateaus are a known problem [1].").claims[0]
    hit = SemanticHit(
        source_id="a",
        source_title="Anchor paper a",
        tier=Tier.PEER_REVIEWED,
        section="1 Introduction",
        page=1,
        quote="Barren plateaus are a known problem in variational circuits.",
        similarity=0.9,
        entailment=0.55,
        contradiction=0.05,
        neutral=0.40,
    )
    finding = decide_semantic(claim, [hit], {1: "a"}, {1}, {})
    assert finding.verdict is Verdict.UNVERIFIABLE
    assert finding.entailment == 0.55


def test_absolute_wording_blocks_support():
    assert goes_beyond("This removes barren plateaus at every depth.", SHALLOW)
    assert goes_beyond("The method always works.", "The method works in tests.")


def test_number_not_in_source_blocks_support():
    assert goes_beyond("It improves gradients by 90%.", SHALLOW)
    assert goes_beyond("It improves gradients by 20%.", SHALLOW) is None


def test_auto_falls_back_to_lexical(monkeypatch):
    """No model: word matching runs and the report says so."""
    import sys

    compare_module = sys.modules["qcompare.compare"]

    def boom():
        raise SemanticUnavailable("no model here")

    monkeypatch.setattr(compare_module, "get_engine", boom)
    lib = library(source("a", [BARren]))
    ledger = compare_document(paper("Barren plateaus appear when the variance of gradients decays with depth [1].", cited=("a",)), lib, engine="auto")
    assert ledger.engine == "lexical"
    assert any("semantic model unavailable" in warning.lower() for warning in ledger.warnings)


def test_semantic_engine_is_required_when_asked(monkeypatch):
    import sys

    compare_module = sys.modules["qcompare.compare"]

    def boom():
        raise SemanticUnavailable("no model here")

    monkeypatch.setattr(compare_module, "get_engine", boom)
    lib = library(source("a", [BARren]))
    with pytest.raises(SemanticUnavailable):
        compare_document(paper("Barren plateaus appear when the variance of gradients decays with depth [1].", cited=("a",)), lib, engine="semantic")
