"""Rewrite the user's paper from the claim ledger: fix what is wrong, keep the rest."""

from __future__ import annotations

import re
from dataclasses import dataclass

from qcompare.library import Library
from qcompare.models import Claim, Finding, Ledger, Severity, Verdict
from qcompare.parse import ParsedPaper, citation_numbers
from qcompare.text import normalize, split_sentences

from .citations import Citation, build_citations

MARKER = "\u0000cite:{}\u0000"
MARKER_RE = re.compile("\u0000cite:([^\u0000]+)\u0000")
BRACKET = re.compile(r"\[(\d+(?:\s*[-,]\s*\d+)*)\]")
SKIP_SECTIONS = {"references", "appendix"}
REFERENCE_TITLES = {"references", "bibliography"}


@dataclass(frozen=True)
class Change:
    claim_id: str
    page: int
    action: str
    before: str
    after: str
    source_id: str
    note: str


@dataclass(frozen=True)
class RewrittenSection:
    title: str
    paragraphs: tuple[str, ...]


@dataclass(frozen=True)
class RewrittenPaper:
    title: str
    sections: tuple[RewrittenSection, ...]
    citations: tuple[Citation, ...]
    changes: tuple[Change, ...]
    warnings: tuple[str, ...]
    inline_order: tuple[int, ...]

    def plain_text(self) -> str:
        chunks = [self.title]
        for section in self.sections:
            chunks.append(section.title)
            chunks.extend(section.paragraphs)
        return "\n\n".join(chunks)


def _key(section_key: str, sentence: str) -> tuple[str, str]:
    return (section_key, normalize(sentence))


def rewrite_paper(paper: ParsedPaper, ledger: Ledger, library: Library) -> RewrittenPaper:
    findings: dict[tuple[str, str], Finding] = {
        _key(finding.claim.section_key, finding.claim.text): finding for finding in ledger.findings
    }
    claims: dict[tuple[str, str], Claim] = {
        _key(claim.section_key, claim.text): claim for claim in paper.claims
    }
    resolved = {ref.index: ref.source_id for ref in ledger.references}
    title_key = normalize(paper.title).casefold()
    changes: list[Change] = []
    warnings: list[str] = []
    used_pages: dict[str, int | None] = {}
    body: list[RewrittenSection] = []

    for section in paper.sections:
        if section.key in SKIP_SECTIONS or section.title.strip().lower() in REFERENCE_TITLES:
            continue
        paragraphs = section.paragraphs or ((section.text,) if section.text else ())
        rewritten: list[str] = []
        for paragraph in paragraphs:
            if normalize(paragraph).casefold() == title_key:
                continue
            sentences = split_sentences(paragraph) or [paragraph]
            pieces: list[str] = []
            for sentence in sentences:
                key = _key(section.key, sentence)
                finding = findings.get(key)
                claim = claims.get(key)
                if finding is None or claim is None:
                    pieces.append(_convert_kept(sentence, resolved, warnings))
                    continue
                text, change = _rewrite_sentence(finding, claim, resolved, warnings, used_pages)
                pieces.append(text)
                if change is not None:
                    changes.append(change)
            merged = _tidy(" ".join(piece for piece in pieces if piece))
            if merged:
                rewritten.append(merged)
        if rewritten:
            body.append(RewrittenSection(title=section.title, paragraphs=tuple(rewritten)))

    order: list[str] = []
    numbered: list[RewrittenSection] = []
    for section in body:
        paragraphs: list[str] = []
        for paragraph in section.paragraphs:
            text, order = _number(paragraph, order)
            paragraphs.append(text)
        numbered.append(RewrittenSection(title=section.title, paragraphs=tuple(paragraphs)))

    citations = build_citations(order, library, used_pages) if order else ()
    return RewrittenPaper(
        title=paper.title,
        sections=tuple(numbered),
        citations=citations,
        changes=tuple(changes),
        warnings=tuple(dict.fromkeys(warnings)),
        inline_order=tuple(range(1, len(order) + 1)),
    )


def _rewrite_sentence(
    finding: Finding,
    claim: Claim,
    resolved: dict[int, str | None],
    warnings: list[str],
    used_pages: dict[str, int | None],
) -> tuple[str, Change | None]:
    before = claim.text

    if finding.verdict is Verdict.CONTRADICTED and finding.evidence:
        best = finding.evidence[0]
        used_pages.setdefault(best.source_id, best.page or claim.page)
        after = f'{best.quote.rstrip(".")} {MARKER.format(best.source_id)}.'
        return after, Change(
            claim_id=claim.id,
            page=claim.page,
            action="replace",
            before=before,
            after=after,
            source_id=best.source_id,
            note=finding.reason,
        )

    text = _convert_kept(before, resolved, warnings)
    action = "keep"
    source_id = ""
    note = ""

    if finding.integrity.value == "misused" and finding.evidence:
        best = finding.evidence[0]
        if best.relation == "supports":
            # Drop the old citation markers, then add the source that does state it.
            text = MARKER_RE.sub("", text)
            text = BRACKET.sub("", text)
            text = _tidy(text.rstrip(" .") + f" {MARKER.format(best.source_id)}.")
            used_pages.setdefault(best.source_id, best.page or claim.page)
            action = "recite"
            source_id = best.source_id
            note = "the cited paper does not state this, cited the source that does"
    elif finding.integrity.value == "not_found":
        text = BRACKET.sub("", text)
        text = _tidy(text)
        action = "drop-citation"
        note = "the cited number is not in the reference list"

    if action == "keep":
        for evidence in finding.evidence:
            if MARKER.format(evidence.source_id) in text:
                used_pages.setdefault(evidence.source_id, evidence.page or claim.page)
        return text, None
    return text, Change(
        claim_id=claim.id,
        page=claim.page,
        action=action,
        before=before,
        after=text,
        source_id=source_id,
        note=note,
    )


def _convert_kept(text: str, resolved: dict[int, str | None], warnings: list[str]) -> str:
    def replace(match: re.Match[str]) -> str:
        numbers = citation_numbers(match.group(0))
        markers: list[str] = []
        for number in numbers:
            source_id = resolved.get(number)
            if source_id:
                if MARKER.format(source_id) not in markers:
                    markers.append(MARKER.format(source_id))
            else:
                warnings.append(f"citation [{number}] removed: the source is not in the library")
        return ", ".join(markers)

    return BRACKET.sub(replace, text)


def _number(text: str, order: list[str]) -> tuple[str, list[str]]:
    def replace(match: re.Match[str]) -> str:
        source_id = match.group(1)
        if source_id not in order:
            order.append(source_id)
        return f"[{order.index(source_id) + 1}]"

    return MARKER_RE.sub(replace, text), order


def _tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"\.\s*\.", ".", text)
    return text.strip()


def change_to_row(change: Change) -> dict[str, str]:
    return {
        "claim_id": change.claim_id,
        "page": str(change.page),
        "action": change.action,
        "source_id": change.source_id,
        "note": change.note,
        "before": change.before,
        "after": change.after,
    }


def summarise(changes: tuple[Change, ...]) -> dict[str, int]:
    out: dict[str, int] = {}
    for change in changes:
        out[change.action] = out.get(change.action, 0) + 1
    return out


__all__ = [
    "Change",
    "RewrittenPaper",
    "RewrittenSection",
    "rewrite_paper",
    "change_to_row",
    "summarise",
    "Severity",
    "Verdict",
]
