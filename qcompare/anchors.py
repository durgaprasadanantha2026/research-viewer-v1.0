"""Pick the anchor sources for a claim, using an IDF weighted overlap score."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .library import Library
from .models import SourceDoc

MIN_ANCHOR_SCORE = 0.34
MIN_SHARED_TOKENS = 3
MAX_ANCHORS = 5


@dataclass(frozen=True)
class IndexedDoc:
    doc: SourceDoc
    sentences: tuple[frozenset[str], ...]


class LibraryIndex:
    """Pre-computed inverse document frequency over the library sentences."""

    def __init__(self, library: Library) -> None:
        self.library = library
        self.docs: tuple[IndexedDoc, ...] = tuple(
            IndexedDoc(doc=doc, sentences=tuple(frozenset(_tokens(s.text)) for s in doc.sentences))
            for doc in library.docs
        )
        document_frequency: dict[str, int] = {}
        total = 0
        for indexed in self.docs:
            for sentence in indexed.sentences:
                total += 1
                for token in sentence:
                    document_frequency[token] = document_frequency.get(token, 0) + 1
        self.idf: dict[str, float] = {
            token: math.log((1 + total) / (1 + count)) + 1.0
            for token, count in document_frequency.items()
        }

    def score(self, claim_tokens: set[str], sentence_tokens: frozenset[str]) -> float:
        if not claim_tokens:
            return 0.0
        shared = claim_tokens & sentence_tokens
        if not shared:
            return 0.0
        denom = sum(self.idf.get(t, 1.0) for t in claim_tokens)
        if denom <= 0:
            return 0.0
        return sum(self.idf.get(t, 1.0) for t in shared) / denom

    def best_sentence(
        self, claim_tokens: set[str], indexed: IndexedDoc
    ) -> tuple[float, int, int]:
        """Return (score, shared token count, sentence index) for the best sentence."""
        best = (0.0, 0, -1)
        for index, sentence in enumerate(indexed.sentences):
            shared = len(claim_tokens & sentence)
            score = self.score(claim_tokens, sentence)
            if (score, shared) > (best[0], best[1]):
                best = (score, shared, index)
        return best

    def minimum_shared(self, claim_tokens: set[str]) -> int:
        return 2 if len(claim_tokens) <= 3 else MIN_SHARED_TOKENS


def select_anchors(
    claim_tokens: set[str],
    index: LibraryIndex,
    cited_source_ids: tuple[str, ...] = (),
    top_k: int = MAX_ANCHORS,
) -> tuple[str, ...]:
    """Return the source ids that this claim must be checked against."""
    if not claim_tokens:
        return tuple(cited_source_ids)
    required_shared = index.minimum_shared(claim_tokens)
    scored: list[tuple[float, int, str]] = []
    for indexed in index.docs:
        score, shared, _ = index.best_sentence(claim_tokens, indexed)
        if score >= MIN_ANCHOR_SCORE and shared >= required_shared:
            scored.append((score, shared, indexed.doc.source.id))
    scored.sort(key=lambda item: (-item[0], item[2]))
    chosen = [sid for _, _, sid in scored[:top_k]]
    for sid in cited_source_ids:
        if sid not in chosen and index.library.by_id(sid) is not None:
            chosen.append(sid)
    return tuple(sorted(set(chosen)))


def _tokens(text: str) -> set[str]:
    from .text import content_tokens

    return content_tokens(text)
