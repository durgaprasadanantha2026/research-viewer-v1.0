import json
from pathlib import Path

import pytest

from qcompare.library import Library, LibraryError, load_library
from qcompare.models import Reference

DEMO = Path(__file__).resolve().parent.parent / "fixtures" / "demo_library"


def test_load_demo_library():
    library = load_library(DEMO)
    assert len(library.sources()) == 4
    ids = sorted(source.id for source in library.sources())
    assert ids == ["src-grover", "src-initialization", "src-noise", "src-trainability"]


def test_resolve_by_doi():
    library = load_library(DEMO)
    reference = Reference(index=1, raw="", doi="10.5555/DEMO.2023.001")
    assert library.resolve(reference).source_id == "src-trainability"


def test_resolve_by_title_and_year():
    library = load_library(DEMO)
    reference = Reference(index=2, raw="", title="Depth-aware initialization for variational circuits", year=2024)
    assert library.resolve(reference).source_id == "src-initialization"


def test_resolve_rejects_wrong_year():
    library = load_library(DEMO)
    reference = Reference(index=3, raw="", title="Trainability of variational quantum circuits", year=2011)
    assert library.resolve(reference).source_id is None


def test_missing_folder_raises(tmp_path: Path):
    with pytest.raises(LibraryError):
        load_library(tmp_path / "nope")


def test_duplicate_ids_raise():
    item = {"source": {"id": "x", "title": "T"}, "sentences": ["Some sentence here."]}
    with pytest.raises(LibraryError):
        Library.from_dicts([item, item])


def test_unknown_tier_raises():
    item = {"source": {"id": "x", "title": "T", "tier": "gold"}, "sentences": ["Some sentence here."]}
    with pytest.raises(LibraryError):
        Library.from_dicts([item])


def test_bad_json_reports_file(tmp_path: Path):
    file = tmp_path / "bad.json"
    file.write_text("{not json", encoding="utf-8")
    with pytest.raises(LibraryError) as error:
        load_library(file)
    assert "bad.json" in str(error.value)


def test_source_without_sentences_raises(tmp_path: Path):
    file = tmp_path / "empty.json"
    file.write_text(json.dumps({"source": {"id": "x", "title": "T"}, "sentences": []}), encoding="utf-8")
    with pytest.raises(LibraryError):
        load_library(file)
