"""The search puts passages that name the asked animal first (P3-D11 A)."""

from __future__ import annotations

from vetai.contracts import Species
from vetai.retrieval.fulltext import Found
from vetai.retrieval.hybrid import named_first


def found(n: int, body: str, section: str = "Signs") -> Found:
    return Found(f"book-{n}:000001", f"book-{n}", section, body, 1, 1, True, 1.0)


PLAIN = "Signs include lethargy and weakness."


def ids(passages: list[Found]) -> list[str]:
    return [f.source_id for f in passages]


def test_a_passage_that_names_the_animal_moves_ahead_of_ones_that_do_not() -> None:
    ranked = [found(1, PLAIN), found(2, PLAIN), found(3, "In dogs, signs include lethargy.")]
    assert ids(named_first(ranked, Species.DOG, window=10)) == ["book-3", "book-1", "book-2"]


def test_the_order_is_otherwise_kept() -> None:
    ranked = [found(1, PLAIN), found(2, "Cats show weakness."), found(3, PLAIN), found(4, "Cats vomit.")]
    assert ids(named_first(ranked, Species.CAT, window=10)) == ["book-2", "book-4", "book-1", "book-3"]


def test_the_heading_counts_as_naming_it() -> None:
    ranked = [found(1, PLAIN), found(2, PLAIN, section="Hypoadrenocorticism in dogs")]
    assert ids(named_first(ranked, Species.DOG, window=10)) == ["book-2", "book-1"]


def test_a_passage_far_down_the_list_is_not_pulled_up() -> None:
    ranked = [found(n, PLAIN) for n in range(1, 5)] + [found(5, "In dogs, signs include lethargy.")]
    assert ids(named_first(ranked, Species.DOG, window=3)) == [
        "book-1",
        "book-2",
        "book-3",
        "book-4",
        "book-5",
    ]


def test_no_species_changes_nothing() -> None:
    ranked = [found(1, PLAIN), found(2, "In dogs, signs include lethargy.")]
    assert named_first(ranked, None, window=10) == ranked
