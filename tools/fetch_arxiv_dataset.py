"""Build a real research-paper CSV from the arXiv API.

This is a stand-in for the Kaggle dataset: same columns, real papers.
Run: python tools/fetch_arxiv_dataset.py --query "variational quantum circuit" --rows 20
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

import requests

API = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
FIELDS = ["paper_id", "title", "authors", "abstract", "published", "url", "doi", "categories", "journal"]


def fetch(query: str, rows: int) -> list[dict[str, str]]:
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": rows,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    response = requests.get(API, params=params, timeout=60)
    response.raise_for_status()
    root = ET.fromstring(response.text)
    records: list[dict[str, str]] = []
    for entry in root.findall("atom:entry", NS):
        raw_id = (entry.findtext("atom:id", default="", namespaces=NS) or "").strip()
        arxiv_id = raw_id.rsplit("/abs/", 1)[-1]
        title = " ".join((entry.findtext("atom:title", default="", namespaces=NS) or "").split())
        abstract = " ".join((entry.findtext("atom:summary", default="", namespaces=NS) or "").split())
        published = (entry.findtext("atom:published", default="", namespaces=NS) or "")[:10]
        authors = [
            " ".join((author.findtext("atom:name", default="", namespaces=NS) or "").split())
            for author in entry.findall("atom:author", NS)
        ]
        doi = (entry.findtext("arxiv:doi", default="", namespaces=NS) or "").strip()
        journal = (entry.findtext("arxiv:journal_ref", default="", namespaces=NS) or "").strip()
        categories = [
            category.get("term", "")
            for category in entry.findall("atom:category", NS)
            if category.get("term")
        ]
        if not title or not abstract:
            continue
        records.append(
            {
                "paper_id": arxiv_id,
                "title": title,
                "authors": "; ".join(a for a in authors if a),
                "abstract": abstract,
                "published": published,
                "url": f"https://arxiv.org/abs/{arxiv_id}",
                "doi": doi,
                "categories": " ".join(categories),
                "journal": journal,
            }
        )
    return records


def write_csv(records: list[dict[str, str]], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch real papers from arXiv into a CSV.")
    parser.add_argument("--query", default="variational quantum circuit trainability")
    parser.add_argument("--rows", type=int, default=20)
    parser.add_argument("--out", default="data/quantum_papers.csv")
    args = parser.parse_args(argv)

    records = fetch(args.query, args.rows)
    if not records:
        print("error: arXiv returned no papers", file=sys.stderr)
        return 2
    path = write_csv(records, Path(args.out))
    print(f"wrote {len(records)} papers to {path}")
    for record in records[:3]:
        print(f"  {record['paper_id']}  {record['title'][:70]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
