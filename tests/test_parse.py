from pathlib import Path

import pytest

from qcompare.parse import ParseError, load_document, parse_text
from tests.pdf_builder import write_pdf

PAPER = """Abstract
Barren plateaus are regions where parameter gradients vanish [1].

1 Introduction
Previous work reports that gradients decay linearly with depth [1].

2 Conclusion
Depth matters.

References
[1] A. Demo and B. Sample, "Trainability of variational circuits," Demo J., vol. 1, no. 2, pp. 1-10, 2023, doi: 10.5555/demo.2023.001.
"""


def test_sections_are_detected():
    paper = parse_text(PAPER, title="Test paper")
    keys = [section.key for section in paper.sections]
    assert "abstract" in keys
    assert "introduction" in keys
    assert "conclusion" in keys
    assert "references" in keys


def test_claims_exclude_references_section():
    paper = parse_text(PAPER)
    assert len(paper.claims) == 2
    assert all(claim.section_key != "references" for claim in paper.claims)
    assert all("[1] A. Demo" not in claim.text for claim in paper.claims)


def test_claim_carries_page_section_type_and_citation():
    paper = parse_text(PAPER)
    claim = paper.claims[0]
    assert claim.section_key == "abstract"
    assert claim.page == 1
    assert claim.ref_indices == (1,)
    assert claim.type.value == "statement"


def test_citation_ranges_expand():
    text = """1 Introduction
Earlier work supports this claim [2], [4]-[6] and [9].

2 Introduction
A second claim cites a written range [4-6] here.
"""
    paper = parse_text(text)
    assert paper.claims[0].ref_indices == (2, 4, 6, 9)
    assert paper.claims[1].ref_indices == (4, 5, 6)


def test_reference_fields_are_parsed():
    paper = parse_text(PAPER)
    reference = paper.references[0]
    assert reference.index == 1
    assert reference.title == "Trainability of variational circuits"
    assert reference.year == 2023
    assert reference.doi == "10.5555/demo.2023.001"


def test_claim_ids_are_unique():
    paper = parse_text(PAPER)
    assert len({claim.id for claim in paper.claims}) == len(paper.claims)


def test_pages_split_on_form_feed():
    text = "Abstract\nFirst claim has enough words [1].\n\f1 Introduction\nSecond claim has enough words [1].\n"
    paper = parse_text(text)
    assert paper.claims[0].page == 1
    assert paper.claims[1].page == 2


def test_empty_document_raises():
    with pytest.raises(ParseError):
        parse_text("   ")


def test_unsupported_file_type_raises(tmp_path: Path):
    file = tmp_path / "paper.docx"
    file.write_text("hello", encoding="utf-8")
    with pytest.raises(ParseError):
        load_document(file)


def test_scaling_claim_is_classified():
    text = "1 Introduction\nThe gradient variance scales exponentially with circuit depth [1].\n"
    paper = parse_text(text)
    assert paper.claims[0].type.value == "scaling"


def test_pdf_text_is_extracted(tmp_path: Path):
    pdf = write_pdf(
        tmp_path / "paper.pdf",
        [
            "Abstract",
            "Barren plateaus are regions where parameter gradients vanish [1].",
            "References",
            "[1] A. Demo, \"Trainability of variational circuits,\" 2023.",
        ],
    )
    paper = load_document(pdf)
    assert paper.claims
    assert "Barren plateaus" in paper.claims[0].text
    assert paper.title == "paper"
