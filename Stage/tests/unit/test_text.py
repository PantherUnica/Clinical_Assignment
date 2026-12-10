"""Text cleanup (P1-T04.1) and clinical tokens (P1-T04.2)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from vetai.text import match_key, normalise
from vetai.text.clinical import (
    clauses,
    content_words,
    extract,
    forbidding_scope,
    mixed_polarity,
    parse_frequency,
    permits,
    polarity,
    qualifiers,
    species_groups,
    unit_without_number,
    unreadable_number,
)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------- normalise


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hepatic fail-\nure", "hepatic failure"),
        ("hepatic fail- \n  ure", "hepatic failure"),
        ("10-\n20 mg/kg", "10-20 mg/kg"),
        ("Dogs-\nCats", "Dogs-\nCats"),  # capital after the break: not a split word
        ("\ufb01broma", "fibroma"),  # ligature
        ("5 \u00b5g/kg", "5 \u03bcg/kg"),  # micro sign becomes Greek mu
        ("0.5\u20131.0", "0.5-1.0"),
        ("kg\u22121", "kg-1"),
        ("re\u00adnal", "renal"),  # soft hyphen
        ("\u2018not\u2019 \u201cso\u201d", "'not' \"so\""),
        ("a\u00a0 \t b", "a b"),
        ("line one  \r\n\r\n  line two\r", "line one\nline two"),
        ("abnom1al refen-ed", "abnom1al refen-ed"),  # OCR damage is left alone, never 'fixed'
    ],
)
def test_normalise(raw: str, expected: str) -> None:
    assert normalise(raw).text == expected


def test_digits_and_decimal_points_are_never_changed() -> None:
    raw = "Dogs: 0.5\u20131.0 mg/kg q8h; 1,000 IU; 12.75 mL; .5 mg; 10-\n20"
    digits = [c for c in raw if c.isdigit() or c == "."]
    assert [c for c in normalise(raw).text if c.isdigit() or c == "."] == digits


def test_position_map_points_back_to_the_original() -> None:
    raw = "Do not use in animals with hepatic fail-\nure.\n\nDogs:  0.5\u20131.0 mg/kg"
    norm = normalise(raw)
    assert len(norm.origin) == len(norm.text)
    start = norm.text.index("hepatic failure")
    s, e = norm.original_span(start, start + len("hepatic failure"))
    assert raw[s:e] == "hepatic fail-\nure"
    start = norm.text.index("0.5-1.0")
    s, e = norm.original_span(start, start + 7)
    assert raw[s:e] == "0.5\u20131.0"
    with pytest.raises(ValueError):
        norm.original_span(5, 5)


def test_match_key_keeps_length() -> None:
    text = "D\u0130OGS\nCats \u00df"
    assert len(match_key(text)) == len(text)
    assert match_key("Dogs:\nCats") == "dogs: cats"


# ---------------------------------------------------------------- quantities


def _q(text: str) -> list[tuple[Decimal, Decimal | None, str]]:
    return [(q.low, q.high, q.unit) for q in extract(match_key(normalise(text).text)).quantities]


@pytest.mark.parametrize(
    ("text", "low", "high", "unit"),
    [
        ("0.5-1.0 mg/kg", "0.5", "1.0", "mg/kg"),
        ("0.5 to 1 mg/kg", "0.5", "1", "mg/kg"),
        ("5 mcg/kg", "5", None, "mcg/kg"),
        ("5 \u00b5g/kg", "5", None, "mcg/kg"),
        ("5 ug/kg", "5", None, "mcg/kg"),
        ("2 mg per dog", "2", None, "mg/animal"),
        ("2 mg/cat", "2", None, "mg/animal"),
        ("10 mg/m\u00b2", "10", None, "mg/m2"),
        ("2 mg kg-1", "2", None, "mg/kg"),
        ("5 mcg/kg/min", "5", None, "mcg/kg/min"),
        ("1,000 IU", "1000", None, "iu"),
        ("0.1 mL/kg", "0.1", None, "ml/kg"),
        ("for 5 days", "5", None, "day"),
        ("2% solution", "2", None, "%"),
        ("stage 3", "3", None, ""),
    ],
)
def test_quantities(text: str, low: str, high: str | None, unit: str) -> None:
    assert _q(text) == [(Decimal(low), Decimal(high) if high else None, unit)]


def test_mg_and_mcg_are_never_the_same_unit() -> None:
    assert _q("1 mg/kg")[0][2] != _q("1 mcg/kg")[0][2]


def test_a_frequency_is_not_read_as_a_quantity() -> None:
    tokens = extract(match_key("10 mg/kg PO every 12 hours"))
    assert [(q.low, q.unit) for q in tokens.quantities] == [(Decimal("10"), "mg/kg")]
    assert [f.hours for f in tokens.frequencies] == ["12"]
    assert [r.route for r in tokens.routes] == ["po"]


def test_body_weight_is_not_a_dose() -> None:
    q = extract(match_key("cats under 5 kg")).quantities[0]
    assert q.unit == "kg" and not q.dose_like
    assert extract(match_key("2 mg/kg")).quantities[0].dose_like


# ---------------------------------------------------------------- frequency and route


@pytest.mark.parametrize(
    ("text", "hours"),
    [
        ("q8h", "8"),
        ("q 12 h", "12"),
        ("q8-12h", "8-12"),
        ("every 8 hours", "8"),
        ("every 8-12 hours", "8-12"),
        ("BID", "12"),
        ("b.i.d.", "12"),
        ("twice daily", "12"),
        ("three times a day", "8"),
        ("t.i.d.", "8"),
        ("q.i.d.", "6"),
        ("once daily", "24"),
        ("SID", "24"),
        ("daily", "24"),
        ("every other day", "48"),
        ("once weekly", "168"),
    ],
)
def test_frequencies(text: str, hours: str) -> None:
    assert parse_frequency(text) == hours


def test_twice_daily_is_not_also_daily() -> None:
    assert [f.hours for f in extract(match_key("2 mg/kg twice daily")).frequencies] == ["12"]


@pytest.mark.parametrize(
    ("text", "route"),
    [
        ("p.o.", "po"),
        ("PO", "po"),
        ("orally", "po"),
        ("by mouth", "po"),
        ("i.v.", "iv"),
        ("intravenously", "iv"),
        ("i.m.", "im"),
        ("s.c.", "sc"),
        ("SQ", "sc"),
        ("subcutaneously", "sc"),
        ("s/c", "sc"),
    ],
)
def test_routes(text: str, route: str) -> None:
    assert [r.route for r in extract(match_key(f"1 mg/kg {text}")).routes] == [route]


# ---------------------------------------------------------------- species, clauses, polarity


def test_species_groups_and_headings() -> None:
    text = "Dogs, Cats: 2 mg/kg.\nNot for use in rabbits or guinea pigs.\nThe catheter is fine."
    groups = species_groups(text, match_key(text))
    assert [(sorted(g.species), g.heading) for g in groups] == [
        (["cat", "dog"], True),
        (["rabbit", "rodent"], False),
    ]


def test_clauses_ignore_abbreviation_dots() -> None:
    text = "Dogs: 1 mg/kg p.o. q12h; 2 mg/kg i.v. e.g. slowly. Cats: 0.5 mg/kg.\nNext line"
    parts = [text[s.start : s.end].strip() for s in clauses(text)]
    assert parts == [
        "Dogs: 1 mg/kg p.o. q12h",
        "2 mg/kg i.v. e.g. slowly",
        "Cats: 0.5 mg/kg",
        "Next line",
    ]


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("do not use in cats", 1),
        ("should not be used", 1),
        ("don't give with nsaids", 1),
        ("contraindicated in renal disease", 1),
        ("should be avoided in cats", 1),
        ("not contraindicated in pregnancy", 0),
        ("give with food", 0),
        ("neither safe nor effective", 1),
        ("contraindications: none known", 1),
        ("contraindications: use in dogs", 0),
    ],
)
def test_polarity(text: str, value: int) -> None:
    assert polarity(text) == value


# ---------------------------------------------------------------- damaged numbers


@pytest.mark.parametrize(
    ("text", "damaged"),
    [
        ("give 1 g/kg i.v.", True),  # the micro sign was lost, so micrograms read as grams
        ("give 0.20.6 mg/kg", True),
        ("give 0.2-0.6 mg/kg", False),
        ("give 5 μg/kg", False),
        ("give 10 mg/kg. 2 days later", False),
    ],
)
def test_unreadable_number(text: str, damaged: bool) -> None:
    assert unreadable_number(match_key(normalise(text).text)) is damaged


def test_unit_without_number() -> None:
    assert unit_without_number("give o.x mg/kg po")
    assert not unit_without_number("give 0.5 mg/kg po")


# ---------------------------------------------------------------- headings that forbid, and unclear clauses


def scopes(text: str) -> list[bool]:
    return forbidding_scope(text, clauses(text))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Contraindications: renal disease. Pregnancy.", [True, True]),
        ("Do not give to: cats. Rabbits.", [True, True]),
        ("CONTRAINDICATIONS Renal disease. DOSES Dogs: 1 mg/kg.", [True, False]),
        ("Contraindications: renal disease. Dose: 1 mg/kg.", [True, False]),
        ("Not contraindicated in: cats.", [False]),
        ("Uses: pain relief.", [False]),
    ],
)
def test_forbidding_scope(text: str, expected: list[bool]) -> None:
    assert scopes(text) == expected


def test_mixed_polarity_and_permits() -> None:
    assert mixed_polarity("not weekly, but daily")
    assert not mixed_polarity("not weekly") and not mixed_polarity("weekly, but daily")
    assert permits("it may be given with food")
    assert not permits("it may not be given with food") and not permits("renal disease")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a loading dose of 2 mg/kg", {"loading"}),
        ("maximum 10 mg in puppies", {"maximum", "young"}),
        ("starting dose, then maintenance", {"initial", "maintenance"}),
        ("2 mg/kg", set()),
    ],
)
def test_qualifiers(text: str, expected: set[str]) -> None:
    assert qualifiers(text) == expected


def test_content_words_drop_negations_but_keep_words_that_change_meaning() -> None:
    assert content_words("do not give before surgery") == {"befor", "surgery"}
