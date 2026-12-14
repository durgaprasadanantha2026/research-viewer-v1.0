"""Find the sentence in a source that speaks to a claim, and check the quote."""

from __future__ import annotations

from .anchors import LibraryIndex
from .models import Evidence, SourceDoc, Tier
from .text import (
    content_tokens,
    direction,
    normalize,
    number_context,
    numbers,
    scaling_words,
)

MIN_EVIDENCE_SCORE = 0.34


class EvidenceError(RuntimeError):
    """Raised when a quote is not a verbatim substring of the source."""


def conflict_reason(claim_text: str, sentence_text: str) -> str | None:
    """Return 'scaling', 'direction' or 'number' when the two statements clash."""
    claim_scaling = scaling_words(claim_text)
    source_scaling = scaling_words(sentence_text)
    if claim_scaling and source_scaling and not (claim_scaling & source_scaling):
        return (
            "scaling: claim says "
            + ", ".join(sorted(claim_scaling))
            + ", source says "
            + ", ".join(sorted(source_scaling))
        )

    claim_direction = direction(claim_text)
    source_direction = direction(sentence_text)
    if claim_direction and source_direction and claim_direction != source_direction:
        return f"direction: claim goes {claim_direction}, source goes {source_direction}"

    claim_numbers = _numbers_with_context(claim_text)
    source_numbers = _numbers_with_context(sentence_text)
    source_values = {(value, unit) for value, unit, _ in source_numbers}
    for claim_value, claim_unit, claim_context in claim_numbers:
        if (claim_value, claim_unit) in source_values:
            continue
        for source_value, source_unit, source_context in source_numbers:
            if claim_unit != source_unit or not (claim_context & source_context):
                continue
            largest = max(abs(claim_value), abs(source_value))
            if largest == 0:
                continue
            if abs(claim_value - source_value) / largest <= 0.05:
                continue
            return (
                f"number: claim says {claim_value:g}{claim_unit}, "
                f"source says {source_value:g}{source_unit}"
            )
    return None


def _numbers_with_context(text: str) -> list[tuple[float, str, set[str]]]:
    return [
        (value, unit, number_context(text, value, unit))
        for value, unit in numbers(text)
    ]


def find_evidence(
    claim_text: str,
    doc: SourceDoc,
    index: LibraryIndex,
    min_score: float = MIN_EVIDENCE_SCORE,
) -> Evidence | None:
    """Return the best supporting or conflicting sentence from one source."""
    indexed = next((d for d in index.docs if d.doc.source.id == doc.source.id), None)
    if indexed is None:
        return None
    claim_tokens = content_tokens(claim_text)
    score, shared, sentence_index = index.best_sentence(claim_tokens, indexed)
    if sentence_index < 0 or score < min_score:
        return None
    if shared < index.minimum_shared(claim_tokens):
        return None
    sentence = doc.sentences[sentence_index]
    quote = normalize(sentence.text)
    document_text = normalize(" ".join(s.text for s in doc.sentences))
    if quote not in document_text:
        raise EvidenceError(
            f"quote is not a verbatim substring of {doc.source.id}: {quote[:80]!r}"
        )
    reason = conflict_reason(claim_text, quote)
    return Evidence(
        source_id=doc.source.id,
        source_title=doc.source.title,
        tier=doc.source.tier,
        section=sentence.section,
        page=sentence.page,
        quote=quote,
        score=round(score, 3),
        relation="supports" if reason is None else "conflict",
        reason=reason or "",
    )


def gather_evidence(
    claim_text: str,
    anchor_ids: tuple[str, ...],
    index: LibraryIndex,
    min_score: float = MIN_EVIDENCE_SCORE,
) -> tuple[Evidence, ...]:
    found: list[Evidence] = []
    for source_id in anchor_ids:
        doc = index.library.by_id(source_id)
        if doc is None:
            continue
        evidence = find_evidence(claim_text, doc, index, min_score=min_score)
        if evidence is not None:
            found.append(evidence)
    found.sort(key=lambda e: (-e.score, e.source_id))
    return tuple(found)


def is_strong_tier(evidence: Evidence) -> bool:
    return evidence.tier in {Tier.PEER_REVIEWED}
