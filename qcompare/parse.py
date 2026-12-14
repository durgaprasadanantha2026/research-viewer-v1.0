"""Parse a paper into pages, sections, references and checkable claims."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .models import Claim, ClaimType, Reference, Section, claim_id
from .text import normalize, numbers, split_sentences


class ParseError(ValueError):
    """Raised when a document cannot be read."""


@dataclass(frozen=True)
class ParsedPaper:
    title: str
    path: str
    text: str
    sha256: str
    pages: tuple[str, ...]
    sections: tuple[Section, ...]
    references: tuple[Reference, ...]
    claims: tuple[Claim, ...]


SECTION_ALIASES = {
    "abstract": "abstract",
    "introduction": "introduction",
    "background": "background",
    "related work": "related work",
    "related works": "related work",
    "prior work": "related work",
    "method": "method",
    "methods": "method",
    "methodology": "method",
    "approach": "method",
    "experiments": "experiments",
    "experiment": "experiments",
    "results": "results",
    "result": "results",
    "evaluation": "evaluation",
    "analysis": "analysis",
    "discussion": "discussion",
    "conclusion": "conclusion",
    "conclusions": "conclusion",
    "limitations": "limitations",
    "future work": "future work",
    "references": "references",
    "bibliography": "references",
    "appendix": "appendix",
    "theory": "theory",
    "implementation": "implementation",
}

NUMBERED_HEADING = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+(.+?)\s*$")
REF_ENTRY = re.compile(r"^\s*\[(\d+)\]\s*(.+?)\s*$")
DOI = re.compile(r"10\.\d{4,9}/[^\s,;\"']+")
YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")
QUOTED = re.compile(r"[\"“]([^\"”]{5,300})[\"”]")
CITATION = re.compile(r"\[(\d+(?:\s*[-,]\s*\d+)*)\]")
SKIP_STARTS = ("figure", "fig.", "table", "algorithm", "listing")
SKIP_SECTION_KEYS = {"references", "appendix"}


def load_document(path: str | Path) -> ParsedPaper:
    file = Path(path)
    if not file.exists():
        raise ParseError(f"file not found: {file}")
    suffix = file.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(file)
    if suffix in {".txt", ".md"}:
        return parse_text(file.read_text(encoding="utf-8"), title=file.stem, path=str(file))
    raise ParseError(f"unsupported file type: {suffix}. Use .pdf, .txt or .md")


def parse_pdf(path: str | Path) -> ParsedPaper:
    file = Path(path)
    pages, title = _pdf_pages(file)
    text = "\n".join(pages)
    if not normalize(text):
        raise ParseError(
            f"{file.name} has no extractable text (scanned image?). Use a text PDF."
        )
    return _build(text, title=title, path=str(file), pages=tuple(pages))


def _pdf_pages(file: Path) -> tuple[list[str], str]:
    """Extract page text with pypdf, then PyMuPDF as a second choice."""
    pages: list[str] = []
    title = file.stem
    try:
        from pypdf import PdfReader
    except ImportError:
        PdfReader = None  # type: ignore[assignment]

    if PdfReader is not None:
        try:
            reader = PdfReader(str(file))
            meta_title = (reader.metadata.title if reader.metadata else None) or ""
            if str(meta_title).strip():
                title = str(meta_title).strip()
            for page in reader.pages:
                pages.append(page.extract_text() or "")
            return pages, title
        except Exception as exc:  # noqa: BLE001 - report the file, not the traceback
            raise ParseError(f"cannot read PDF {file.name}: {exc}") from exc

    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise ParseError(
            "PDF support needs pypdf. Run: python -m pip install pypdf. "
            "Or convert the paper to .txt."
        ) from exc
    try:
        with fitz.open(file) as doc:
            meta_title = (doc.metadata or {}).get("title") or ""
            if meta_title.strip():
                title = meta_title.strip()
            for page in doc:
                pages.append(page.get_text("text"))
    except Exception as exc:  # noqa: BLE001
        raise ParseError(f"cannot read PDF {file.name}: {exc}") from exc
    return pages, title





    text = "\n".join(pages)
    if not normalize(text):
        raise ParseError(
            f"{file.name} has no extractable text (scanned image?). Use a text PDF."
        )
    return _build(text, title=title, path=str(file), pages=tuple(pages))


def parse_text(text: str, title: str = "", path: str = "<memory>") -> ParsedPaper:
    raw = text.replace("\r\n", "\n").replace("\r", "\n")
    pages = tuple(raw.split("\f")) if "\f" in raw else (raw,)
    pages = tuple(p for p in pages) or ("",)
    return _build(raw.replace("\f", "\n"), title=title or "Untitled paper", path=path, pages=pages)


def _build(text: str, title: str, path: str, pages: tuple[str, ...]) -> ParsedPaper:
    body = normalize(text)
    if not body:
        raise ParseError("document has no text")
    sections, blocks = _split_sections(pages)
    references = _parse_references(blocks)
    claims = _extract_claims(blocks)
    if not claims:
        raise ParseError("no claims found in this document")
    return ParsedPaper(
        title=title,
        path=path,
        text=body,
        sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
        pages=pages,
        sections=tuple(sections),
        references=tuple(references),
        claims=tuple(claims),
    )


def _heading(line: str) -> tuple[str, str] | None:
    """Return (title, canonical key) if the line is a section heading."""
    stripped = line.strip()
    if not stripped or len(stripped) > 80 or stripped.endswith("."):
        return None
    match = NUMBERED_HEADING.match(stripped)
    if match:
        title = match.group(2).strip()
        key = _canonical(title)
        if key or len(title.split()) <= 6:
            return (title, key or title.lower())
        return None
    key = _canonical(stripped)
    if key:
        return (stripped, key)
    if stripped.isupper() and 1 <= len(stripped.split()) <= 6 and any(c.isalpha() for c in stripped):
        return (stripped.title(), stripped.lower())
    return None


def _canonical(title: str) -> str:
    low = re.sub(r"\s+", " ", title.strip().rstrip(":.").lower())
    return SECTION_ALIASES.get(low, "")


def _split_sections(pages: tuple[str, ...]) -> tuple[list[Section], list[tuple[Section, list[str]]]]:
    sections: list[Section] = []
    blocks: list[tuple[Section, list[str]]] = []
    current_title = "Body"
    current_key = "body"
    current_page = 1
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        if buffer and "\n".join(buffer).strip():
            text = "\n".join(buffer).strip()
            section = Section(
                title=current_title,
                key=current_key,
                page=current_page,
                text=text,
                paragraphs=_paragraphs(buffer),
            )
            sections.append(section)
            blocks.append((section, buffer[:]))
        buffer = []

    for page_index, page in enumerate(pages, start=1):
        for line in page.split("\n"):
            head = _heading(line)
            if head:
                flush()
                current_title, current_key = head
                current_page = page_index
                continue
            if line.strip():
                buffer.append(line)
            elif buffer and buffer[-1] != "":
                buffer.append("")
    flush()
    return sections, blocks


def _paragraphs(lines: list[str]) -> tuple[str, ...]:
    """Group lines into paragraphs at blank lines, then normalise each one."""
    paragraphs: list[str] = []
    current: list[str] = []
    for line in lines:
        if line == "":
            if current:
                paragraphs.append(normalize("\n".join(current)))
                current = []
        else:
            current.append(line)
    if current:
        paragraphs.append(normalize("\n".join(current)))
    return tuple(p for p in paragraphs if p)


def _parse_references(blocks: list[tuple[Section, list[str]]]) -> list[Reference]:
    entries: dict[int, str] = {}
    order: list[int] = []
    for section, lines in blocks:
        if section.key != "references":
            continue
        for line in lines:
            match = REF_ENTRY.match(line)
            if match:
                index = int(match.group(1))
                entries[index] = match.group(2).strip()
                order.append(index)
            elif line.strip() and order:
                last = order[-1]
                entries[last] = (entries[last] + " " + line.strip()).strip()
    references: list[Reference] = []
    for index in sorted(order):
        raw = entries[index]
        references.append(_reference_fields(index, raw))
    return references


def _reference_fields(index: int, raw: str) -> Reference:
    raw = normalize(raw)
    doi_match = DOI.search(raw)
    doi = doi_match.group(0).rstrip(".").lower() if doi_match else None
    years = YEAR.findall(raw)
    year = int(years[-1]) if years else None
    quoted = QUOTED.search(raw)
    title = quoted.group(1).strip() if quoted else ""
    title = title.rstrip(".,;")
    authors = ""
    if quoted:
        authors = raw[: quoted.start()].strip().strip(",").strip()
    return Reference(
        index=index,
        raw=raw,
        title=title,
        authors=authors,
        year=year,
        doi=doi,
    )


def _extract_claims(blocks: list[tuple[Section, list[str]]]) -> list[Claim]:
    claims: list[Claim] = []
    for section, lines in blocks:
        if section.key in SKIP_SECTION_KEYS:
            continue
        text = normalize("\n".join(lines))
        for sentence in split_sentences(text):
            sentence = sentence.strip()
            if not _is_claim(sentence):
                continue
            refs = _citations(sentence)
            claims.append(
                Claim(
                    id=claim_id(section.key, section.page, len(claims), sentence),
                    text=sentence,
                    page=section.page,
                    section=section.title,
                    section_key=section.key,
                    type=classify(sentence),
                    ref_indices=refs,
                    numbers=tuple(numbers(sentence)),
                )
            )
    return claims


def _is_claim(sentence: str) -> bool:
    low = sentence.lower()
    if len(sentence.split()) < 5:
        return False
    if low.startswith(SKIP_STARTS):
        return False
    if sentence.isupper():
        return False
    if sum(c.isalpha() for c in sentence) < 15 and "=" not in sentence:
        return False
    return True


def citation_numbers(text: str) -> tuple[int, ...]:
    """Numbers inside [n] markers, with ranges such as [2-4] expanded."""
    return _citations(text)


def _citations(text: str) -> tuple[int, ...]:
    found: list[int] = []
    for match in CITATION.finditer(text):
        for part in match.group(1).split(","):
            part = part.strip()
            if not part:
                continue
            if re.fullmatch(r"\d+\s*-\s*\d+", part):
                start, end = (int(x) for x in re.split(r"\s*-\s*", part))
                if start <= end and end - start <= 30:
                    found.extend(range(start, end + 1))
            elif part.isdigit():
                found.append(int(part))
    return tuple(dict.fromkeys(found))


def classify(text: str) -> ClaimType:
    low = text.lower()
    if "=" in text or "∝" in text or re.search(r"\bo\s*\(", low):
        return ClaimType.EQUATION
    if re.search(r"\b(scales?|scaling|grows?|decays?|vanishes|increases?|decreases?)\b", low) and re.search(
        r"\b(linear|exponential|polynomial|logarithmic|quadratic|depth|width|qubits?)\b", low
    ):
        return ClaimType.SCALING
    if re.search(r"\d", text) and re.search(r"%|percent|fidelity|accuracy|error rate|probability", low):
        return ClaimType.RESULT
    if re.search(r"\b(we|this paper|our work)\b.*\b(propose|introduce|present|define|develop)\b", low):
        return ClaimType.METHOD
    if re.search(r"\b(assume|assumption|assuming|we model|under .*noise)\b", low):
        return ClaimType.ASSUMPTION
    return ClaimType.STATEMENT
