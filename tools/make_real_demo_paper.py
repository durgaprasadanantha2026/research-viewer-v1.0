"""Build a test paper from real arXiv abstracts, for the real-dataset check.

The paper restates real sentences from real abstracts and cites them, so the
comparison and the revised paper can be checked against real sources.

Run: python tools/make_real_demo_paper.py
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from qcompare.text import split_sentences  # noqa: E402

DATA = Path("data/quantum_papers.csv")
OUT = Path("fixtures/real_paper_demo.txt")
PICK = 3


def pick_sentences(abstract: str, count: int = 2) -> list[str]:
    chosen: list[str] = []
    for sentence in split_sentences(abstract):
        words = sentence.split()
        if 10 <= len(words) <= 32 and not sentence.lower().startswith(("we ", "here ", "in this")):
            chosen.append(sentence)
        if len(chosen) >= count:
            break
    return chosen


def reference(index: int, row: dict[str, str]) -> str:
    authors = row["authors"].split(";")
    if len(authors) == 1:
        author_text = authors[0].strip()
    elif len(authors) == 2:
        author_text = f"{authors[0].strip()} and {authors[1].strip()}"
    else:
        author_text = ", ".join(a.strip() for a in authors[:6])
        if len(authors) > 6:
            author_text += " et al."
        else:
            author_text = ", and ".join([", ".join(a.strip() for a in authors[:-1]), authors[-1].strip()])
    year = (row.get("published") or "")[:4]
    arxiv = re.search(r"(\d{4}\.\d{4,5})", row.get("paper_id", ""))
    if arxiv:
        return f'[{index}] {author_text}, "{row["title"]}," {year}, arXiv:{arxiv.group(1)}.'
    doi = row.get("doi") or ""
    if doi:
        return f'[{index}] {author_text}, "{row["title"]}," {year}, doi: {doi}.'
    return f'[{index}] {author_text}, "{row["title"]}," {year}.'


def build(rows: list[dict[str, str]], pick: int = PICK) -> str:
    chosen = rows[:pick]
    lines: list[str] = ["Abstract"]
    claims: list[tuple[str, int]] = []
    for number, row in enumerate(chosen, start=1):
        for sentence in pick_sentences(row["abstract"]):
            claims.append((sentence, number))
    for sentence, number in claims[:2]:
        lines.append(f"{sentence.rstrip('.')} [{number}].")
    lines.append("")
    lines.append("1 Introduction")
    for sentence, number in claims[2:]:
        lines.append(f"{sentence.rstrip('.')} [{number}].")
    lines.append("")
    lines.append("2 Conclusion")
    lines.append(
        "The results above follow the cited studies on variational quantum circuits [1]."
    )
    lines.append("")
    lines.append("References")
    for number, row in enumerate(chosen, start=1):
        lines.append(reference(number, row))
    return "\n".join(lines) + "\n"


def main() -> int:
    with DATA.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) < PICK:
        print(f"error: need at least {PICK} papers in {DATA}")
        return 2
    OUT.write_text(build(rows), encoding="utf-8")
    print(f"wrote {OUT} from {PICK} real papers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
