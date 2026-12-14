import csv
import json
from pathlib import Path

import pytest

from qcompare.compare import compare_document
from qcompare.dataset import DatasetError, load_dataset, map_columns
from qcompare.library import LibraryError, load_library
from qcompare.parse import load_document
from qpaper.pipeline import produce_paper

ROOT = Path(__file__).resolve().parent.parent
REAL_CSV = ROOT / "data" / "quantum_papers.csv"
REAL_PAPER = ROOT / "fixtures" / "real_paper_demo.txt"

ROW = {
    "paper_id": "2401.00002",
    "title": "Depth-aware initialization for variational circuits",
    "authors": "C. Example; D. Sample",
    "abstract": "Depth-aware initialization keeps gradients large. It reduces the cost of training.",
    "published": "2024-01-05",
    "url": "https://arxiv.org/abs/2401.00002",
    "doi": "",
}


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> Path:
    columns = columns or list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_csv_maps_to_the_source_schema(tmp_path: Path):
    path = write_csv(tmp_path / "papers.csv", [ROW])
    docs, report = load_dataset(path)
    assert report.used == 1
    assert report.rows == 1
    source = docs[0].source
    assert source.title == ROW["title"]
    assert source.authors == ("C. Example", "D. Sample")
    assert source.year == 2024
    assert source.url == ROW["url"]
    assert source.synthetic is False
    assert source.verified is True
    assert source.id == "arxiv-2401.00002"
    assert docs[0].sentences
    assert docs[0].sentences[0].text.startswith("Depth-aware initialization")


def test_column_aliases_are_accepted(tmp_path: Path):
    row = {
        "Paper ID": "abc",
        "Title": "A paper",
        "Author": "A. Demo",
        "Summary": "This summary has enough words to become a sentence.",
        "Year": "2021",
        "Link": "https://example.org/paper.pdf",
    }
    path = write_csv(tmp_path / "aliases.csv", [row])
    docs, report = load_dataset(path)
    assert report.used == 1
    source = docs[0].source
    assert source.year == 2021
    assert source.url == "https://example.org/paper.pdf"


def test_json_list_is_supported(tmp_path: Path):
    path = tmp_path / "papers.json"
    path.write_text(json.dumps([ROW]), encoding="utf-8")
    docs, _ = load_dataset(path)
    assert docs[0].source.title == ROW["title"]


def test_jsonl_is_supported(tmp_path: Path):
    path = tmp_path / "papers.jsonl"
    path.write_text(json.dumps(ROW) + "\n", encoding="utf-8")
    docs, _ = load_dataset(path)
    assert docs[0].source.title == ROW["title"]


def test_missing_file_raises(tmp_path: Path):
    with pytest.raises(DatasetError) as error:
        load_dataset(tmp_path / "nope.csv")
    assert "not found" in str(error.value)


def test_empty_file_raises(tmp_path: Path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DatasetError) as error:
        load_dataset(path)
    assert "empty" in str(error.value)


def test_header_only_file_raises(tmp_path: Path):
    path = write_csv(tmp_path / "header.csv", [ROW])
    path.write_text(",".join(ROW.keys()) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError) as error:
        load_dataset(path)
    assert "no rows" in str(error.value)


def test_missing_title_column_raises_with_the_columns_found(tmp_path: Path):
    path = tmp_path / "bad.csv"
    path.write_text("body,year\nsome text,2020\n", encoding="utf-8")
    with pytest.raises(DatasetError) as error:
        load_dataset(path)
    message = str(error.value)
    assert "title" in message
    assert "body" in message


def test_rows_without_abstract_are_skipped(tmp_path: Path):
    empty = dict(ROW, paper_id="2401.00003", title="No abstract here", abstract="")
    path = write_csv(tmp_path / "mixed.csv", [ROW, empty])
    docs, report = load_dataset(path)
    assert report.used == 1
    assert report.skipped == 1


def test_all_rows_unusable_raises(tmp_path: Path):
    empty = dict(ROW, abstract="")
    path = write_csv(tmp_path / "useless.csv", [empty])
    with pytest.raises(DatasetError) as error:
        load_dataset(path)
    assert "none has both a title and an abstract" in str(error.value)


def test_duplicate_ids_are_skipped(tmp_path: Path):
    path = write_csv(tmp_path / "dupes.csv", [ROW, ROW])
    docs, report = load_dataset(path)
    assert report.used == 1
    assert report.skipped == 1


def test_doi_builds_a_link_and_peer_reviewed_tier(tmp_path: Path):
    row = dict(ROW, doi="10.5555/demo.2024.001", url="", paper_id="")
    path = write_csv(tmp_path / "doi.csv", [row])
    docs, _ = load_dataset(path)
    source = docs[0].source
    assert source.url == "https://doi.org/10.5555/demo.2024.001"
    assert source.tier.value == "peer_reviewed"


def test_journal_ref_year_is_cleaned(tmp_path: Path):
    row = dict(ROW, journal="Quantum 8, 1239 (2024)", doi="10.22331/q-2024-02-01-1239")
    path = write_csv(tmp_path / "journal.csv", [row])
    docs, _ = load_dataset(path)
    assert docs[0].source.venue == "Quantum 8, 1239"


def test_map_columns_reports_missing_fields():
    mapping, missing = map_columns(["title", "abstract"])
    assert mapping["title"] == "title"
    assert "id" not in mapping
    assert missing == ()


def test_load_library_accepts_a_dataset_file(tmp_path: Path):
    path = write_csv(tmp_path / "papers.csv", [ROW])
    library = load_library(path)
    assert len(library.sources()) == 1
    assert library.report is not None
    assert library.report.used == 1
    assert all(not source.synthetic for source in library.sources())


def test_load_library_still_reads_a_source_folder():
    library = load_library(ROOT / "fixtures" / "demo_library")
    assert len(library.sources()) == 4
    assert library.report is None


def test_load_library_rejects_unknown_file(tmp_path: Path):
    path = tmp_path / "papers.docx"
    path.write_text("x", encoding="utf-8")
    with pytest.raises(LibraryError):
        load_library(path)


def test_parquet_is_supported_when_available(tmp_path: Path):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    path = tmp_path / "papers.parquet"
    pd.DataFrame([ROW]).to_parquet(path)
    docs, _ = load_dataset(path)
    assert docs[0].source.title == ROW["title"]


@pytest.mark.skipif(not REAL_CSV.exists(), reason="real dataset not fetched")
def test_real_dataset_loads_without_synthetic_flags():
    library = load_library(REAL_CSV)
    assert library.report is not None
    assert library.report.used >= 10
    assert all(not source.synthetic for source in library.sources())
    assert all(source.url for source in library.sources())


@pytest.mark.skipif(not (REAL_CSV.exists() and REAL_PAPER.exists()), reason="real fixtures missing")
def test_real_dataset_report_has_no_synthetic_warning():
    library = load_library(REAL_CSV)
    ledger = compare_document(load_document(REAL_PAPER), library, engine="lexical")
    assert not any("synthetic" in warning.lower() for warning in ledger.warnings)
    assert ledger.findings
    assert any(f.verdict.value == "supported" for f in ledger.findings)


@pytest.mark.skipif(not (REAL_CSV.exists() and REAL_PAPER.exists()), reason="real fixtures missing")
def test_real_dataset_paper_uses_real_links(tmp_path: Path):
    artifacts = produce_paper(REAL_PAPER, REAL_CSV, tmp_path, engine="lexical")
    assert artifacts.pdf.exists()
    assert artifacts.dataset is not None
    assert artifacts.clean
    citations = json.loads(artifacts.citations.read_text(encoding="utf-8"))
    assert citations
    assert all(c["domain"] == "arxiv.org" for c in citations)
    assert all(c["pageUrl"] and "#page=" in c["pageUrl"] for c in citations)
    markdown = artifacts.markdown.read_text(encoding="utf-8")
    assert "synthetic" not in markdown.lower()
