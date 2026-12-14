"""Verified library: load source documents and resolve references to them."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from .dataset import DatasetError, load_dataset
from .models import Reference, Source, SourceDoc, SourceSentence, Tier
from .text import title_key


class LibraryError(ValueError):
    """Raised when a library file or folder is not valid."""


def _parse_tier(value: str) -> Tier:
    try:
        return Tier(value)
    except ValueError as exc:
        raise LibraryError(f"unknown source tier: {value!r}") from exc


def source_doc_from_dict(data: dict, where: str = "<dict>") -> SourceDoc:
    if not isinstance(data, dict) or "source" not in data or "sentences" not in data:
        raise LibraryError(f"{where}: expected keys 'source' and 'sentences'")
    raw_source = data["source"]
    if not isinstance(raw_source, dict) or not raw_source.get("id") or not raw_source.get("title"):
        raise LibraryError(f"{where}: source needs 'id' and 'title'")
    authors = raw_source.get("authors") or []
    if isinstance(authors, str):
        authors = [authors]
    source = Source(
        id=str(raw_source["id"]),
        title=str(raw_source["title"]),
        authors=tuple(str(a) for a in authors),
        year=raw_source.get("year"),
        venue=str(raw_source.get("venue", "")),
        doi=(str(raw_source["doi"]).lower() if raw_source.get("doi") else None),
        tier=_parse_tier(raw_source.get("tier", "preprint")),
        verified=bool(raw_source.get("verified", True)),
        synthetic=bool(raw_source.get("synthetic", False)),
        kind=str(raw_source.get("kind", "") or ""),
        volume=str(raw_source.get("volume", "") or ""),
        issue=str(raw_source.get("issue", "") or ""),
        pages=str(raw_source.get("pages", "") or ""),
        month=str(raw_source.get("month", "") or ""),
        publisher=str(raw_source.get("publisher", "") or ""),
        url=(str(raw_source["url"]) if raw_source.get("url") else None),
    )
    sentences: list[SourceSentence] = []
    for item in data["sentences"]:
        if isinstance(item, str):
            text = item
            section = ""
            page = 0
        elif isinstance(item, dict):
            text = item.get("text", "")
            section = item.get("section", "")
            page = int(item.get("page", 0) or 0)
        else:
            raise LibraryError(f"{where}: each sentence must be a string or an object")
        if not str(text).strip():
            raise LibraryError(f"{where}: empty sentence")
        sentences.append(SourceSentence(text=str(text).strip(), section=str(section), page=page))
    if not sentences:
        raise LibraryError(f"{where}: source {source.id} has no sentences")
    return SourceDoc(source=source, sentences=tuple(sentences))


DATASET_SUFFIXES = {".csv", ".tsv", ".jsonl", ".ndjson", ".parquet"}


def load_library(path: str | Path) -> "Library":
    """Load a library from a folder of source JSON files or a dataset file.

    A dataset file is a real research-paper table (Kaggle CSV, JSON, JSONL or
    Parquet). A missing or empty dataset raises an error; there is no silent
    fallback to demo papers.
    """
    source_path = Path(path)
    if not source_path.exists():
        raise LibraryError(f"library not found: {source_path}")

    if source_path.is_dir():
        files = sorted(p for p in source_path.glob("*.json"))
        if not files:
            raise LibraryError(f"no .json source files in {source_path}")
        docs = []
        for file in files:
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise LibraryError(f"{file.name}: invalid JSON: {exc}") from exc
            docs.append(source_doc_from_dict(data, where=file.name))
        return Library(tuple(docs))

    suffix = source_path.suffix.lower()
    if suffix in DATASET_SUFFIXES:
        return _library_from_dataset(source_path)
    if suffix == ".json":
        try:
            data = json.loads(source_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise LibraryError(f"{source_path.name}: invalid JSON: {exc}") from exc
        if isinstance(data, list) or (
            isinstance(data, dict)
            and any(key in data for key in ("papers", "records", "data", "items", "rows"))
        ):
            return _library_from_dataset(source_path)
        return Library((source_doc_from_dict(data, where=source_path.name),))
    raise LibraryError(
        f"unsupported library file: {source_path.name}. "
        "Use a folder of .json sources, or a dataset (.csv, .json, .jsonl, .parquet)."
    )


def _library_from_dataset(path: Path) -> "Library":
    try:
        docs, report = load_dataset(path)
    except DatasetError as exc:
        raise LibraryError(str(exc)) from exc
    return Library(tuple(docs), report=report)


@dataclass(frozen=True)
class Library:
    docs: tuple[SourceDoc, ...]
    report: object | None = None  # DatasetReport when loaded from a dataset file

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for doc in self.docs:
            if doc.source.id in seen:
                raise LibraryError(f"duplicate source id: {doc.source.id}")
            seen.add(doc.source.id)

    @classmethod
    def from_dicts(cls, items: list[dict]) -> "Library":
        return cls(tuple(source_doc_from_dict(item, where=f"item {i}") for i, item in enumerate(items)))

    def sources(self) -> tuple[Source, ...]:
        return tuple(doc.source for doc in self.docs)

    def by_id(self, source_id: str) -> SourceDoc | None:
        for doc in self.docs:
            if doc.source.id == source_id:
                return doc
        return None

    def resolve(self, reference: Reference) -> Reference:
        """Attach a library source id to a reference when the match is strong."""
        source_id = self._match(reference)
        return Reference(
            index=reference.index,
            raw=reference.raw,
            title=reference.title,
            authors=reference.authors,
            year=reference.year,
            doi=reference.doi,
            source_id=source_id,
        )

    def _match(self, reference: Reference) -> str | None:
        if reference.doi:
            doi = reference.doi.lower()
            for doc in self.docs:
                if doc.source.doi and doc.source.doi.lower() == doi:
                    return doc.source.id
        if not reference.title:
            return None
        wanted = title_key(reference.title)
        if not wanted:
            return None
        best: tuple[float, str] | None = None
        for doc in self.docs:
            have = title_key(doc.source.title)
            if not have:
                continue
            if wanted == have:
                ratio = 1.0
            elif wanted in have or have in wanted:
                ratio = 0.95
            else:
                ratio = SequenceMatcher(None, wanted, have).ratio()
            if doc.source.year and reference.year and abs(doc.source.year - reference.year) > 1:
                ratio -= 0.25
            if ratio >= 0.86 and (best is None or ratio > best[0]):
                best = (ratio, doc.source.id)
        return best[1] if best else None


def resolve_references(references: tuple[Reference, ...], library: Library) -> tuple[Reference, ...]:
    return tuple(library.resolve(ref) for ref in references)


def doi_from_text(text: str) -> str | None:
    match = re.search(r"10\.\d{4,9}/[^\s,;\"']+", text)
    return match.group(0).rstrip(".").lower() if match else None
