from qcompare.models import Source, Tier
from qpaper.ieee import (
    Severity,
    format_reference,
    has_errors,
    ieee_author,
    ieee_authors,
    lint,
)

JOURNAL = Source(
    id="j1",
    title="Trainability of variational quantum circuits",
    authors=("A. Demo", "B. Sample"),
    year=2023,
    venue="Demo J. Quantum Inf.",
    doi="10.5555/demo.2023.001",
    tier=Tier.PEER_REVIEWED,
    kind="journal",
    volume="1",
    issue="1",
    pages="1-10",
    month="3",
)

CONFERENCE = Source(
    id="c1",
    title="Noise-aware simulation of variational circuits",
    authors=("D. Fixture",),
    year=2022,
    venue="Proc. Demo Conf. Quantum Comput.",
    doi="10.5555/demo.2022.003",
    tier=Tier.PEER_REVIEWED,
    kind="conference",
    pages="20-28",
)

PREPRINT = Source(
    id="p1",
    title="Depth-aware initialization for variational circuits",
    authors=("C. Example",),
    year=2024,
    venue="arXiv preprint",
    url="https://arxiv.org/abs/2401.00002",
    tier=Tier.PREPRINT,
    kind="preprint",
)


def test_single_author():
    assert ieee_authors(("A. Demo",)) == "A. Demo"


def test_two_authors_use_and():
    assert ieee_authors(("A. Demo", "B. Sample")) == "A. Demo and B. Sample"


def test_three_authors_use_serial_comma():
    assert ieee_authors(("A. Demo", "B. Sample", "C. Other")) == "A. Demo, B. Sample, and C. Other"


def test_seven_authors_use_et_al():
    authors = tuple(f"{chr(65 + i)}. Person" for i in range(7))
    assert ieee_authors(authors).endswith("et al.")


def test_full_name_becomes_initials():
    assert ieee_author("Ada Lovelace") == "A. Lovelace"
    assert ieee_author("A. Demo") == "A. Demo"


def test_journal_reference():
    reference = format_reference(JOURNAL)
    assert reference == (
        'A. Demo and B. Sample, "Trainability of variational quantum circuits," '
        "Demo J. Quantum Inf., vol. 1, no. 1, pp. 1-10, Mar. 2023, "
        "doi: 10.5555/demo.2023.001."
    )


def test_conference_reference():
    reference = format_reference(CONFERENCE)
    assert reference == (
        'D. Fixture, "Noise-aware simulation of variational circuits," '
        "in Proc. Demo Conf. Quantum Comput., 2022, pp. 20-28, doi: 10.5555/demo.2022.003."
    )


def test_preprint_reference():
    assert format_reference(PREPRINT) == (
        'C. Example, "Depth-aware initialization for variational circuits," '
        "2024, arXiv:2401.00002."
    )


def test_reference_ends_with_one_period_and_no_double_comma():
    for source in (JOURNAL, CONFERENCE, PREPRINT):
        reference = format_reference(source)
        assert reference.endswith(".")
        assert not reference.endswith("..")
        assert ",," not in reference
        assert '" ,' not in reference


def test_lint_passes_for_the_demo_sources():
    issues = lint([JOURNAL, CONFERENCE], [1, 2])
    assert not has_errors(issues)
    assert not issues


def test_lint_warns_for_preprint():
    issues = lint([PREPRINT], [1])
    assert not has_errors(issues)
    assert any(issue.code == "tier" for issue in issues)


def test_lint_catches_out_of_order_numbers():
    issues = lint([JOURNAL, CONFERENCE], [2, 1])
    assert has_errors(issues)


def test_lint_catches_missing_title_and_author():
    broken = Source(id="x", title="", authors=(), year=2023, venue="J.", doi="10.1/x")
    codes = {issue.code for issue in lint([broken], [1])}
    assert {"title", "authors"} <= codes


def test_lint_catches_full_name_author():
    broken = Source(
        id="x", title="A title", authors=("Ada Lovelace",), year=2023, venue="J.", doi="10.1/x"
    )
    issues = lint([broken], [1])
    assert not any(issue.code == "author-format" for issue in issues)


def test_lint_warns_when_no_link():
    no_link = Source(id="x", title="A title", authors=("A. Demo",), year=2023, venue="J.")
    issues = lint([no_link], [1])
    assert any(issue.code == "link" and issue.severity is Severity.WARNING for issue in issues)


def test_lint_catches_duplicate_titles():
    issues = lint([JOURNAL, JOURNAL], [1, 2])
    assert any(issue.code == "duplicate" for issue in issues)
