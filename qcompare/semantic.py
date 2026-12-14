"""Semantic verification: embedding retrieval plus NLI entailment.

The rule is strict on purpose. A claim is `supported` only when an NLI model
says the source passage entails it, with a clear margin over `neutral`, and no
rule guard fires. Everything else falls back to `unverifiable`.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass

from .library import Library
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
from .evidence import conflict_reason
from .text import normalize, numbers
from .verdicts import compute_integrity, fix_text

EMBED_MODEL = os.environ.get("QCOMPARE_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
NLI_MODEL = os.environ.get("QCOMPARE_NLI_MODEL", "")
NLI_FALLBACKS = (
    "cross-encoder/nli-deberta-v3-xsmall",
    "cross-encoder/nli-MiniLM2-L6-H768",
)

# A claim is supported only above this entailment probability, and only when it
# beats `neutral` by this margin. Borderline cases stay unverifiable.
ENTAIL_THRESHOLD = 0.70
ENTAIL_MARGIN = 0.15
CONTRADICT_THRESHOLD = 0.70
RETRIEVE_TOP_K = 4

ABSOLUTE_WORDS = {
    "all",
    "always",
    "any",
    "completely",
    "entirely",
    "every",
    "guarantee",
    "guarantees",
    "impossible",
    "never",
    "none",
    "prove",
    "proves",
    "universally",
}


CITATION = re.compile(r"\s*\[\d+(?:\s*[-,]\s*\d+)*\]")


class SemanticUnavailable(RuntimeError):
    """Raised when no embedding or NLI model can be loaded."""


def clean_claim(text: str) -> str:
    """Drop citation markers. They push an NLI model to 'neutral'."""
    return re.sub(r"\s+", " ", CITATION.sub("", text)).strip()


@dataclass(frozen=True)
class SemanticHit:
    source_id: str
    source_title: str
    tier: Tier
    section: str
    page: int
    quote: str
    similarity: float
    entailment: float
    contradiction: float
    neutral: float

    @property
    def label(self) -> str:
        scores = {
            "entailment": self.entailment,
            "contradiction": self.contradiction,
            "neutral": self.neutral,
        }
        return max(scores, key=scores.get)


def _softmax(row) -> list[float]:
    values = [float(value) for value in row]
    top = max(values)
    exps = [math.exp(value - top) for value in values]
    total = sum(exps)
    return [value / total for value in exps]


class SemanticEngine:
    """Embedding index over the library plus a cross-encoder NLI model."""

    def __init__(
        self,
        embed_model: str = EMBED_MODEL,
        nli_model: str | None = None,
        device: str | None = None,
    ) -> None:
        try:
            from sentence_transformers import CrossEncoder, SentenceTransformer
        except ImportError as exc:  # pragma: no cover - depends on the machine
            raise SemanticUnavailable(
                "sentence-transformers is not installed. Run: python -m pip install sentence-transformers"
            ) from exc

        self.embed_model = embed_model
        self._encoder = SentenceTransformer(embed_model, device=device)
        self._nli = None
        self.nli_model = ""
        candidates = [nli_model] if nli_model else ([NLI_MODEL] if NLI_MODEL else list(NLI_FALLBACKS))
        errors: list[str] = []
        for name in candidates:
            try:
                self._nli = CrossEncoder(name, device=device)
                self.nli_model = name
                break
            except Exception as exc:  # noqa: BLE001 - try the next model
                errors.append(f"{name}: {exc}")
        if self._nli is None:  # pragma: no cover - depends on the machine
            raise SemanticUnavailable("no NLI model could be loaded: " + "; ".join(errors))
        raw_labels = getattr(self._nli.model.config, "id2label", None) or {}
        self._labels = {int(index): str(label).lower() for index, label in raw_labels.items()}
        if not self._labels:  # the usual cross-encoder order
            self._labels = {0: "contradiction", 1: "entailment", 2: "neutral"}
        self._cache: dict[str, tuple[list[str], object, list[tuple[object, object]]]] = {}

    def _index(self, library: Library):
        key = "|".join(f"{doc.source.id}:{len(doc.sentences)}" for doc in library.docs)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        texts: list[str] = []
        owners: list[tuple[object, object]] = []
        for doc in library.docs:
            for sentence in doc.sentences:
                texts.append(sentence.text)
                owners.append((doc, sentence))
        vectors = self._encoder.encode(
            texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False
        )
        entry = (texts, vectors, owners)
        self._cache[key] = entry
        return entry

    def verify(self, claim_text: str, library: Library, top_k: int = RETRIEVE_TOP_K) -> list[SemanticHit]:
        """Return the closest passages with their NLI scores."""
        texts, vectors, owners = self._index(library)
        if not texts:
            return []
        hypothesis = clean_claim(claim_text)
        query = self._encoder.encode([hypothesis], normalize_embeddings=True)[0]
        similarities = vectors @ query
        order = similarities.argsort()[::-1][: max(1, top_k)]
        pairs = [[owners[index][1].text, hypothesis] for index in order]
        logits = self._nli.predict(pairs)
        hits: list[SemanticHit] = []
        for index, row in zip(order, logits):
            probabilities = _softmax(row)
            scores = {
                self._labels.get(position, f"label{position}"): value
                for position, value in enumerate(probabilities)
            }
            doc, sentence = owners[index]
            hits.append(
                SemanticHit(
                    source_id=doc.source.id,
                    source_title=doc.source.title,
                    tier=doc.source.tier,
                    section=sentence.section,
                    page=sentence.page,
                    quote=normalize(sentence.text),
                    similarity=round(float(similarities[index]), 3),
                    entailment=round(scores.get("entailment", 0.0), 3),
                    contradiction=round(scores.get("contradiction", 0.0), 3),
                    neutral=round(scores.get("neutral", 0.0), 3),
                )
            )
        return hits


_ENGINE: SemanticEngine | None = None


def get_engine() -> SemanticEngine:
    """Load the model once per process."""
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = SemanticEngine()
    return _ENGINE


def reset_engine() -> None:
    global _ENGINE
    _ENGINE = None


def goes_beyond(claim_text: str, quote: str) -> str | None:
    """Return a reason when the claim adds something the source does not say."""
    claim_low = claim_text.lower()
    quote_low = quote.lower()
    claim_absolutes = {word for word in ABSOLUTE_WORDS if re.search(rf"\b{word}\b", claim_low)}
    quote_absolutes = {word for word in ABSOLUTE_WORDS if re.search(rf"\b{word}\b", quote_low)}
    extra = claim_absolutes - quote_absolutes
    if extra:
        return "absolute wording not in the source: " + ", ".join(sorted(extra))

    quote_numbers = numbers(quote)
    for value, unit in numbers(claim_text):
        if not unit:
            continue
        same_unit = [(other, u) for other, u in quote_numbers if u == unit]
        if not same_unit:
            return f"number {value:g}{unit} does not appear in the source"
        if not any(
            abs(value - other) <= 0.05 * max(abs(value), abs(other), 1)
            for other, _ in same_unit
        ):
            other, other_unit = same_unit[0]
            return f"number: claim says {value:g}{unit}, source says {other:g}{other_unit}"
    return None


def _evidence(hit: SemanticHit, relation: str, reason: str) -> Evidence:
    return Evidence(
        source_id=hit.source_id,
        source_title=hit.source_title,
        tier=hit.tier,
        section=hit.section,
        page=hit.page,
        quote=hit.quote,
        score=hit.entailment if relation == "supports" else hit.contradiction,
        relation=relation,
        reason=reason,
    )


def decide_semantic(
    claim: Claim,
    hits: list[SemanticHit],
    resolved: dict[int, str | None],
    known_references: set[int],
    references: dict[int, Reference] | None = None,
) -> Finding:
    related_ids = {hit.source_id for hit in hits}
    decisive: list[Evidence] = []
    best_neutral: SemanticHit | None = None
    claim_text = clean_claim(claim.text)

    # An exact copy of a source sentence is the strongest form of entailment.
    # The model is not asked about it, so it cannot get it wrong.
    claim_key = normalize(claim_text).casefold().rstrip(".")
    for hit in hits:
        if normalize(hit.quote).casefold().rstrip(".") == claim_key:
            evidence = _evidence(hit, "supports", "the claim repeats the source sentence")
            evidence = Evidence(
                source_id=evidence.source_id,
                source_title=evidence.source_title,
                tier=evidence.tier,
                section=evidence.section,
                page=evidence.page,
                quote=evidence.quote,
                score=1.0,
                relation="supports",
                reason=evidence.reason,
            )
            decisive.append(evidence)
            continue
        rule = conflict_reason(claim_text, hit.quote)
        if rule:
            decisive.append(_evidence(hit, "conflict", rule))
            continue
        if hit.entailment >= ENTAIL_THRESHOLD and hit.entailment - hit.neutral >= ENTAIL_MARGIN:
            beyond = goes_beyond(claim_text, hit.quote)
            if beyond:
                best_neutral = best_neutral or hit
                continue
            decisive.append(_evidence(hit, "supports", ""))
            continue
        if hit.contradiction >= CONTRADICT_THRESHOLD and hit.contradiction > hit.entailment:
            decisive.append(
                _evidence(hit, "conflict", f"the source contradicts this (p={hit.contradiction:.2f})")
            )
            continue
        best_neutral = best_neutral or hit

    integrity = compute_integrity(
        claim, tuple(decisive), resolved, known_references, related_ids=related_ids
    )
    supports = [item for item in decisive if item.relation == "supports"]
    conflicts = [item for item in decisive if item.relation != "supports"]

    best_support = max((item.score for item in supports), default=0.0)
    best_conflict = max((item.score for item in conflicts), default=0.0)
    # A single stray contradictory passage must not overturn a clear match.
    decisive_conflict = bool(conflicts) and best_conflict >= best_support + 0.05

    if decisive_conflict:
        peer_reviewed = any(TIER_RANK[item.tier] >= TIER_RANK[Tier.PEER_REVIEWED] for item in conflicts)
        independent = len({item.source_id for item in conflicts}) >= 2
        if peer_reviewed or independent:
            verdict = Verdict.CONTRADICTED
            severity = Severity.ERROR
        else:
            verdict = Verdict.UNVERIFIABLE
            severity = Severity.GAP
        reason = conflicts[0].reason
    elif supports:
        verdict = Verdict.SUPPORTED
        severity = Severity.NONE
        reason = ""
    else:
        verdict = Verdict.UNVERIFIABLE if claim.has_citation else Verdict.NEEDS_SOURCE
        severity = Severity.GAP
        reason = "no source passage entails this claim"
        if best_neutral is not None:
            reason += (
                f"; closest passage scored entailment {best_neutral.entailment:.2f}"
                f" (needs {ENTAIL_THRESHOLD:.2f})"
            )

    if integrity is Integrity.MISUSED:
        severity = Severity.ERROR
        reason = (reason + "; the cited paper does not entail this").strip("; ")
    if integrity is Integrity.NOT_FOUND:
        severity = Severity.ERROR
        reason = (reason + "; the cited number is not in the reference list").strip("; ")
    if integrity is Integrity.NO_CITATION and supports and severity is Severity.NONE:
        severity = Severity.GAP
        reason = (reason + "; no citation for the supporting source").strip("; ")

    confidence = round(
        max(
            [item.score for item in decisive]
            + ([best_neutral.entailment] if best_neutral else [0.0])
        ),
        3,
    )
    best = decisive[0] if decisive else None
    fix = fix_text(claim, verdict, integrity, tuple(decisive), references)
    if verdict is Verdict.UNVERIFIABLE and best_neutral is not None and not decisive:
        fix = (
            "No source entails this claim. The closest passage is "
            f'"{best_neutral.quote}" [{best_neutral.source_id}], but it does not support it. '
            "Soften the claim or add a source that states it."
        )

    return Finding(
        claim=claim,
        verdict=verdict,
        severity=severity,
        integrity=integrity,
        confidence=confidence,
        evidence=tuple(decisive),
        cited_sources=tuple(sorted({resolved[i] for i in claim.ref_indices if resolved.get(i)})),
        conflict=bool(supports and conflicts),
        reason=reason,
        fix=fix,
        entailment=round(
            best.score if best else (best_neutral.entailment if best_neutral else 0.0), 3
        ),
        contradiction=round(
            max([item.score for item in conflicts] or [0.0]), 3
        ),
        engine="semantic",
    )


__all__ = [
    "CONTRADICT_THRESHOLD",
    "ENTAIL_MARGIN",
    "ENTAIL_THRESHOLD",
    "SemanticEngine",
    "SemanticHit",
    "SemanticUnavailable",
    "clean_claim",
    "conflict_reason",
    "decide_semantic",
    "get_engine",
    "goes_beyond",
    "reset_engine",
]
