"""IEEE reference formatting and a lint gate that must pass before export."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from qcompare.models import Source


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    severity: Severity
    source_id: str = ""


MONTHS = {
    "1": "Jan.", "2": "Feb.", "3": "Mar.", "4": "Apr.", "5": "May", "6": "Jun.",
    "7": "Jul.", "8": "Aug.", "9": "Sep.", "10": "Oct.", "11": "Nov.", "12": "Dec.",
}

# Unicode-aware so names such as "Koßmann" and "Nádori" pass the check.
_NAMEPART = r"[^\W\d_][^\W\d_]*(?:['\u2019\-][^\W\d_]+)*"
INITIALS = re.compile(rf"^(?:[^\W\d_]\.\s*)+{_NAMEPART}$")
SURNAME_ONLY = re.compile(rf"^{_NAMEPART}$")


def ieee_author(name: str) -> str:
    """'Ada Lovelace' -> 'A. Lovelace'. 'A. Demo' is kept."""
    cleaned = " ".join(name.split())
    if not cleaned:
        return ""
    if INITIALS.match(cleaned) or SURNAME_ONLY.match(cleaned):
        return cleaned
    parts = cleaned.split()
    if len(parts) == 1:
        return cleaned
    surname = parts[-1]
    initials = " ".join(f"{part[0].upper()}." for part in parts[:-1] if part)
    return f"{initials} {surname}"


def ieee_authors(authors: tuple[str, ...]) -> str:
    names = [ieee_author(a) for a in authors if a.strip()]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 6:
        if len(names) == 2:
            return f"{names[0]} and {names[1]}"
        return ", ".join(names[:-1]) + ", and " + names[-1]
    return f"{names[0]} et al."


def _kind(source: Source) -> str:
    if source.kind:
        return source.kind
    if source.doi:
        return "journal"
    if source.url and "arxiv.org" in source.url:
        return "preprint"
    if source.url:
        return "web"
    return "preprint"


def _arxiv_id(source: Source) -> str:
    if source.url:
        match = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5})", source.url)
        if match:
            return match.group(1)
    return ""


def format_reference(source: Source) -> str:
    """One IEEE reference, without the leading [n]."""
    authors = ieee_authors(source.authors)
    title = source.title.strip().rstrip(".")
    year = str(source.year) if source.year else ""
    kind = _kind(source)
    month = MONTHS.get(source.month.strip(), source.month.strip())
    prefix = f"{authors}, " if authors else ""

    if kind == "journal":
        reference = f'{prefix}"{title},"'
        if source.venue:
            reference += f" {source.venue.strip()}"
        if source.volume:
            reference += f", vol. {source.volume}"
        if source.issue:
            reference += f", no. {source.issue}"
        if source.pages:
            reference += f", pp. {source.pages}"
        tail = " ".join(x for x in [month, year] if x)
        if tail:
            reference += f", {tail}"
        if source.doi:
            reference += f", doi: {source.doi}"
        elif source.url:
            reference += f". [Online]. Available: {source.url}"
        return _finish(reference)

    if kind == "conference":
        reference = f'{prefix}"{title},"'
        if source.venue:
            reference += f" in {source.venue.strip()}"
        if year:
            reference += f", {year}"
        if source.pages:
            reference += f", pp. {source.pages}"
        if source.doi:
            reference += f", doi: {source.doi}"
        elif source.url:
            reference += f". [Online]. Available: {source.url}"
        return _finish(reference)

    if kind == "book":
        reference = f"{prefix}{title}"
        if source.publisher:
            reference += f". {source.publisher}"
        if year:
            reference += f", {year}"
        return _finish(reference)

    if kind == "web":
        reference = f"{prefix}\"{title}.\""
        if source.venue:
            reference += f" {source.venue}."
        if year:
            reference += f" {year}."
        reference += f" Accessed: {month or 'Jan.'} 1, {year or '2026'}."
        if source.url:
            reference += f" [Online]. Available: {source.url}"
        return reference.rstrip() if source.url else _finish(reference)

    # preprint / arXiv
    arxiv = _arxiv_id(source)
    if arxiv:
        reference = f"{prefix}\"{title},\" {year}, arXiv:{arxiv}"
    else:
        reference = f"{prefix}\"{title},\""
        if source.venue:
            reference += f" {source.venue},"
        if year:
            reference += f" {year}"
        if source.url:
            reference += f". [Online]. Available: {source.url}"
    return _finish(reference)


def _finish(text: str) -> str:
    text = " ".join(text.split())
    text = text.replace(" ,", ",").replace(",.", ".")
    if not text.endswith("."):
        text += "."
    return text


def lint(citations: list[Source], inline_order: list[int]) -> list[Issue]:
    """Check the reference list and the inline numbers. Errors block export."""
    issues: list[Issue] = []

    if inline_order != sorted(inline_order):
        issues.append(
            Issue(
                "numbering",
                "Inline citation numbers are not in order of first appearance.",
                Severity.ERROR,
            )
        )
    expected = list(range(1, len(citations) + 1))
    if inline_order != expected:
        issues.append(
            Issue(
                "numbering",
                f"Inline numbers {inline_order} do not match the reference list 1..{len(citations)}.",
                Severity.ERROR,
            )
        )

    seen_titles: set[str] = set()
    for number, source in enumerate(citations, start=1):
        sid = source.id
        if not source.title.strip():
            issues.append(Issue("title", f"[{number}] has no title.", Severity.ERROR, sid))
        if not source.authors:
            issues.append(Issue("authors", f"[{number}] has no authors.", Severity.ERROR, sid))
        for author in source.authors:
            formatted = ieee_author(author)
            if not INITIALS.match(formatted) and not SURNAME_ONLY.match(formatted):
                issues.append(
                    Issue(
                        "author-format",
                        f"[{number}] author {author!r} is not 'A. Surname'.",
                        Severity.ERROR,
                        sid,
                    )
                )
        if not source.year:
            issues.append(Issue("year", f"[{number}] has no year.", Severity.ERROR, sid))
        elif not re.fullmatch(r"(19|20)\d{2}", str(source.year)):
            issues.append(Issue("year", f"[{number}] year is not 4 digits.", Severity.ERROR, sid))
        kind = _kind(source)
        if kind in {"journal", "conference"} and not source.venue:
            issues.append(Issue("venue", f"[{number}] has no venue.", Severity.ERROR, sid))
        if not source.doi and not source.url:
            issues.append(
                Issue(
                    "link",
                    f"[{number}] has no DOI and no URL, so a reader cannot open it.",
                    Severity.WARNING,
                    sid,
                )
            )
        if len(source.authors) > 6 and "et al" not in ieee_authors(source.authors):
            issues.append(Issue("et-al", f"[{number}] needs et al.", Severity.ERROR, sid))
        if kind == "journal" and not source.volume:
            issues.append(Issue("volume", f"[{number}] has no volume.", Severity.WARNING, sid))
        if kind == "journal" and not source.pages:
            issues.append(Issue("pages", f"[{number}] has no pages.", Severity.WARNING, sid))
        text = format_reference(source)
        if "*" in text or "<i>" in text:
            issues.append(Issue("markup", f"[{number}] contains markup characters.", Severity.ERROR, sid))
        if source.tier.value == "preprint":
            issues.append(
                Issue(
                    "tier",
                    f"[{number}] is a preprint, not peer reviewed.",
                    Severity.WARNING,
                    sid,
                )
            )
        key = source.title.strip().lower()
        if key in seen_titles:
            issues.append(Issue("duplicate", f"[{number}] repeats a title.", Severity.ERROR, sid))
        seen_titles.add(key)

    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(issue.severity is Severity.ERROR for issue in issues)
