"""Verdict and severity rules. Rules first, model second: no model here."""

from __future__ import annotations

from .models import (
    TIER_RANK,
    Claim,
    Evidence,
    Finding,
    Integrity,
    Reference,
    Severity,
    Tier,
    Verdict,
)
from .text import has_condition, hedge_words

STRONG_SUPPORT = 0.55


def compute_integrity(
    claim: Claim,
    evidence: tuple[Evidence, ...],
    resolved: dict[int, str | None],
    known_references: set[int],
    related_ids: set[str] | None = None,
) -> Integrity:
    """Judge how the claim uses its citations."""
    if not claim.ref_indices:
        return Integrity.NO_CITATION

    cited_ids: list[str] = []
    missing: list[int] = []
    for index in claim.ref_indices:
        if index not in known_references:
            missing.append(index)
            continue
        source_id = resolved.get(index)
        if source_id:
            cited_ids.append(source_id)

    if missing and not cited_ids:
        return Integrity.NOT_FOUND
    if not cited_ids:
        return Integrity.UNCHECKED

    supporting = {e.source_id for e in evidence if e.relation == "supports"}
    conflicting = {e.source_id for e in evidence if e.relation != "supports"}
    related = related_ids or set()

    if any(source_id in supporting for source_id in cited_ids):
        return Integrity.VERIFIED
    if any(source_id in conflicting for source_id in cited_ids):
        return Integrity.MISUSED
    # The cited paper is related but does not entail the claim: not a misuse,
    # just unchecked. A cited paper with no related passage is a misuse.
    if any(source_id in related for source_id in cited_ids):
        return Integrity.UNCHECKED
    return Integrity.MISUSED


def decide(
    claim: Claim,
    evidence: tuple[Evidence, ...],
    resolved: dict[int, str | None],
    known_references: set[int],
    references: dict[int, Reference] | None = None,
) -> Finding:
    integrity = compute_integrity(claim, evidence, resolved, known_references)
    supports = tuple(e for e in evidence if e.relation == "supports")
    conflicts = tuple(e for e in evidence if e.relation != "supports")
    conflict = bool(supports and conflicts)

    if conflicts:
        peer_reviewed = any(TIER_RANK[e.tier] >= TIER_RANK[Tier.PEER_REVIEWED] for e in conflicts)
        independent = len({e.source_id for e in conflicts}) >= 2
        if peer_reviewed or independent:
            verdict = Verdict.CONTRADICTED
            severity = Severity.ERROR
            reason = f"{conflicts[0].source_title}: {conflicts[0].reason}"
        else:
            verdict = Verdict.PARTIALLY_SUPPORTED
            severity = Severity.RISK
            reason = "conflict with a preprint only, not with a verified source"
    elif supports:
        best = max(supports, key=lambda e: (e.score, e.source_id))
        if best.score >= STRONG_SUPPORT and not hedge_words(claim.text) and not has_condition(best.quote):
            verdict = Verdict.SUPPORTED
            severity = Severity.NONE
            reason = ""
        else:
            verdict = Verdict.PARTIALLY_SUPPORTED
            severity = Severity.RISK
            if has_condition(best.quote):
                reason = "the source states this with a condition"
            else:
                reason = "the source is related but the match is not exact"
    else:
        if claim.has_citation:
            verdict = Verdict.UNVERIFIABLE
            severity = Severity.GAP
            reason = "no related statement found in the cited or anchor sources"
        else:
            verdict = Verdict.NEEDS_SOURCE
            severity = Severity.GAP
            reason = "no citation and no matching source"

    if integrity is Integrity.MISUSED:
        severity = Severity.ERROR
        reason = (reason + "; the cited paper does not state this").strip("; ")
    if integrity is Integrity.NOT_FOUND:
        severity = Severity.ERROR
        reason = (reason + "; the cited number is not in the reference list").strip("; ")
    if integrity is Integrity.NO_CITATION and supports:
        reason = (reason + "; no citation for the supporting source").strip("; ")
        if severity is Severity.NONE:
            severity = Severity.GAP

    confidence = round(max((e.score for e in evidence), default=0.0), 3)
    return Finding(
        claim=claim,
        verdict=verdict,
        severity=severity,
        integrity=integrity,
        confidence=confidence,
        evidence=evidence,
        cited_sources=tuple(sorted({resolved[i] for i in claim.ref_indices if resolved.get(i)})),
        conflict=conflict,
        reason=reason,
        fix=fix_text(claim, verdict, integrity, evidence, references),
    )


def fix_text(
    claim: Claim,
    verdict: Verdict,
    integrity: Integrity,
    evidence: tuple[Evidence, ...],
    references: dict[int, Reference] | None,
) -> str:
    best = evidence[0] if evidence else None
    if integrity is Integrity.NOT_FOUND:
        missing = ", ".join(f"[{i}]" for i in claim.ref_indices)
        return f"{missing} is not in the reference list. Fix the citation."
    if verdict is Verdict.SUPPORTED and integrity is Integrity.NO_CITATION and best is not None:
        return f'Add a citation for this statement: "{best.quote}" [{best.source_id}]'
    if verdict is Verdict.SUPPORTED:
        return "No change. Keep the citation."
    if verdict is Verdict.CONTRADICTED and best is not None:
        return f'Replace with: "{best.quote}" [{best.source_id}]'
    if verdict is Verdict.PARTIALLY_SUPPORTED and best is not None:
        return f'Add the condition: "{best.quote}" [{best.source_id}]'
    if integrity is Integrity.MISUSED:
        cited = ", ".join(f"[{i}]" for i in claim.ref_indices)
        return f"{cited} does not state this. Cite the source that does, or remove the claim."
    if verdict is Verdict.UNVERIFIABLE:
        return "No verified source found. Mark this as the authors' own observation, or add a source."
    return "Add a citation, or state this as the authors' hypothesis."
