"""Small builders so each rule test reads as one claim and one source."""

from __future__ import annotations

from qcompare.library import Library
from qcompare.parse import ParsedPaper, parse_text


def source(
    source_id: str,
    sentences: list[str],
    tier: str = "peer_reviewed",
    year: int = 2023,
    title: str | None = None,
) -> dict:
    return {
        "source": {
            "id": source_id,
            "title": title or f"Anchor paper {source_id}",
            "year": year,
            "tier": tier,
            "synthetic": True,
        },
        "sentences": [{"text": text} for text in sentences],
    }


def library(*sources: dict) -> Library:
    return Library.from_dicts(list(sources))


def paper(claim: str, cited: tuple[str, ...] = ("a",), section: str = "1 Introduction") -> ParsedPaper:
    references = "\n".join(
        f'[{index}] A. Demo, "Anchor paper {source_id}," 2023.'
        for index, source_id in enumerate(cited, start=1)
    )
    body = f"{section}\n{claim}\n"
    if references:
        body += f"\nReferences\n{references}\n"
    return parse_text(body)
