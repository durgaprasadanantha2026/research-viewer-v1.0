"""Load a real research-paper dataset (Kaggle CSV/JSON/JSONL/Parquet) as a library.

The loader never invents a source. A missing, empty or unusable file raises
DatasetError, so the app cannot fall back to demo papers without saying so.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .models import Source, SourceDoc, SourceSentence, Tier
from .text import split_sentences

# Column names seen in research-paper datasets, in order of preference.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "id": ("paper_id", "paperid", "arxiv_id", "id", "uid", "key", "identifier"),
    "title": ("title", "paper_title", "name", "heading"),
    "authors": ("authors", "author", "authors_parsed", "creator", "contributors"),
    "text": ("abstract", "summary", "description", "text", "full_text", "body", "content"),
    "date": ("published", "publication_date", "published_date", "date", "year", "updated", "created"),
    "url": ("url", "link", "paper_url", "arxiv_url", "pdf_url", "doi_url"),
    "doi": ("doi", "digital_object_identifier"),
    "venue": ("journal", "venue", "source", "publisher", "conference"),
    "categories": ("categories", "category", "subject", "field", "topics"),
}

SUPPORTED_SUFFIXES = {".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".parquet"}
YEAR = re.compile(r"\b(19\d{2}|20\d{2})\b")
ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5})(v\d+)?")
SLUG = re.compile(r"[^a-z0-9]+")


class DatasetError(ValueError):
    """Raised when the dataset is missing, empty or has no usable columns."""


@dataclass(frozen=True)
class DatasetReport:
    path: str
    rows: int
    used: int
    skipped: int
    columns: dict[str, str]
    missing_columns: tuple[str, ...]


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def map_columns(fieldnames: Iterable[str]) -> tuple[dict[str, str], tuple[str, ...]]:
    """Map our schema names to the dataset's column names."""
    available = {_norm(name): name for name in fieldnames if name}
    mapping: dict[str, str] = {}
    for key, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in available:
                mapping[key] = available[alias]
                break
    missing = tuple(key for key in ("title", "text") if key not in mapping)
    return mapping, missing


def _read_rows(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    suffix = path.suffix.lower()
    if suffix in {".csv", ".tsv"}:
        delimiter = "\t" if suffix == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            rows = [dict(row) for row in reader]
            return rows, list(reader.fieldnames or [])
    if suffix in {".jsonl", ".ndjson"}:
        rows = []
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows, list(rows[0].keys()) if rows else []
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            for key in ("papers", "records", "data", "items", "rows"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
        if not isinstance(data, list):
            raise DatasetError(
                f"{path.name}: expected a list of papers, or an object with a 'papers' list"
            )
        rows = [row for row in data if isinstance(row, dict)]
        return rows, list(rows[0].keys()) if rows else []
    if suffix == ".parquet":
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise DatasetError(
                "Parquet needs pandas and pyarrow. Run: python -m pip install pandas pyarrow"
            ) from exc
        frame = pd.read_parquet(path)
        return frame.to_dict(orient="records"), [str(c) for c in frame.columns]
    raise DatasetError(f"{path.name}: unsupported dataset format {suffix}")


def _authors(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple)):
        names: list[str] = []
        for item in value:
            if isinstance(item, (list, tuple)):
                parts = [str(part).strip() for part in item if str(part).strip()]
                if parts:
                    names.append(" ".join(reversed(parts)) if len(parts) == 2 else " ".join(parts))
            else:
                names.append(str(item).strip())
        return tuple(name for name in names if name)
    text = str(value).strip()
    if not text:
        return ()
    for separator in (";", "|"):
        if separator in text:
            return tuple(part.strip() for part in text.split(separator) if part.strip())
    if " and " in text:
        return tuple(part.strip() for part in text.split(" and ") if part.strip())
    return (text,)


def _year(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and 1900 <= int(value) <= 2100:
        return int(value)
    match = YEAR.search(str(value))
    return int(match.group(1)) if match else None


def _arxiv_id(value: str) -> str:
    match = ARXIV_ID.search(value or "")
    return match.group(1) if match else ""


def _slug(text: str) -> str:
    return SLUG.sub("-", text.lower()).strip("-")[:60]


def _source_from_row(row: dict[str, Any], columns: dict[str, str], index: int) -> SourceDoc | None:
    def get(key: str) -> Any:
        column = columns.get(key)
        return row.get(column) if column else None

    title = " ".join(str(get("title") or "").split())
    text = " ".join(str(get("text") or "").split())
    if not title or not text:
        return None

    raw_id = str(get("id") or "").strip()
    doi = str(get("doi") or "").strip().lower() or None
    url = str(get("url") or "").strip() or None
    venue = " ".join(str(get("venue") or "").split())
    # arXiv journal_ref often ends with "(2024)"; the year is a separate field.
    venue = re.sub(r"\s*\(\d{4}\)\s*$", "", venue).strip()
    arxiv = _arxiv_id(raw_id) or _arxiv_id(url or "")
    if not url and arxiv:
        url = f"https://arxiv.org/abs/{arxiv}"
    if not url and doi:
        url = f"https://doi.org/{doi}"

    if arxiv:
        identifier = f"arxiv-{arxiv}"
    else:
        identifier = _slug(raw_id) or (f"doi-{_slug(doi)}" if doi else "")
    if not identifier:
        identifier = "paper-" + hashlib.sha1(title.encode("utf-8")).hexdigest()[:10]

    tier = Tier.PEER_REVIEWED if (doi or venue) else Tier.PREPRINT
    kind = "journal" if doi else "preprint"
    if not venue:
        venue = "arXiv preprint" if arxiv else ""

    source = Source(
        id=identifier,
        title=title,
        authors=_authors(get("authors")),
        year=_year(get("date")),
        venue=venue,
        doi=doi,
        tier=tier,
        verified=True,
        synthetic=False,
        kind=kind,
        url=url,
    )
    sentences = tuple(
        SourceSentence(text=sentence, section="Abstract", page=1)
        for sentence in split_sentences(text)
        if len(sentence.split()) >= 4
    )
    if not sentences:
        return None
    return SourceDoc(source=source, sentences=sentences)


def load_dataset(path: str | Path, limit: int | None = None) -> tuple[list[SourceDoc], DatasetReport]:
    """Read a dataset file and return source documents plus a load report."""
    file = Path(path)
    if not file.exists():
        raise DatasetError(
            f"dataset not found: {file}. Download the Kaggle research-papers file and pass its path."
        )
    if file.stat().st_size == 0:
        raise DatasetError(f"dataset is empty: {file}")
    if file.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise DatasetError(
            f"{file.name}: unsupported format. Use one of {', '.join(sorted(SUPPORTED_SUFFIXES))}"
        )

    try:
        rows, fieldnames = _read_rows(file)
    except json.JSONDecodeError as exc:
        raise DatasetError(f"{file.name}: invalid JSON: {exc}") from exc
    if not rows:
        raise DatasetError(f"dataset has no rows: {file}")

    columns, missing = map_columns(fieldnames)
    if missing:
        raise DatasetError(
            f"{file.name}: cannot find a {', '.join(missing)} column. "
            f"Columns found: {', '.join(str(name) for name in fieldnames) or 'none'}"
        )

    docs: list[SourceDoc] = []
    seen: set[str] = set()
    skipped = 0
    for index, row in enumerate(rows):
        doc = _source_from_row(row, columns, index)
        if doc is None:
            skipped += 1
            continue
        if doc.source.id in seen:
            skipped += 1
            continue
        seen.add(doc.source.id)
        docs.append(doc)
        if limit is not None and len(docs) >= limit:
            break

    if not docs:
        raise DatasetError(
            f"{file.name}: {len(rows)} rows, but none has both a title and an abstract. "
            f"Columns found: {', '.join(str(name) for name in fieldnames)}"
        )

    report = DatasetReport(
        path=str(file),
        rows=len(rows),
        used=len(docs),
        skipped=skipped,
        columns=columns,
        missing_columns=missing,
    )
    return docs, report


__all__ = [
    "COLUMN_ALIASES",
    "DatasetError",
    "DatasetReport",
    "SUPPORTED_SUFFIXES",
    "load_dataset",
    "map_columns",
]
