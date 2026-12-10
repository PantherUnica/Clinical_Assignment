"""Clinical tokens in normalised text (P1-T04.2): quantities, frequencies, routes, species, negation.

Every function takes a match key (`vetai.text.match_key`: lower case, same length as the normalised
text), so every span found is a span in the normalised text.

Extraction order matters and is fixed: frequencies first ("every 12 hours" is a frequency, not the
quantity "12 hours"), then routes, then quantities with units, then bare numbers. Each pass blanks out
what the earlier passes found.

Units are compared as canonical strings. mcg, ug and the Greek-mu form are one unit; mg and mcg are
never equal. "per dog" and "per cat" become "per animal". A range keeps both ends.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# ---------------------------------------------------------------- spans and blanking


@dataclass(frozen=True)
class Span:
    start: int
    end: int

    def inside(self, start: int, end: int) -> bool:
        return start <= self.start and self.end <= end


def blank(text: str, spans: list[Span]) -> str:
    """Replace each span with spaces, keeping the length."""
    chars = list(text)
    for span in spans:
        for i in range(span.start, span.end):
            chars[i] = " "
    return "".join(chars)


# ---------------------------------------------------------------- frequencies


@dataclass(frozen=True)
class Frequency:
    """How often, as the interval in hours ("8", "8-12", "24", "168")."""

    hours: str
    span: Span


_H = r"(?:h|hr|hrs|hours?)"
_FREQUENCY_PATTERNS: tuple[tuple[re.Pattern[str], str | None], ...] = (
    (re.compile(rf"(?<![\w.])q\s?(\d+)\s?-\s?(\d+)\s?{_H}(?![a-z])"), None),
    (re.compile(rf"(?<![\w.])q\s?(\d+)\s?{_H}(?![a-z])"), None),
    (re.compile(rf"\bevery\s+(\d+)\s?-\s?(\d+)\s*{_H}(?![a-z])"), None),
    (re.compile(rf"\bevery\s+(\d+)\s*{_H}(?![a-z])"), None),
    (re.compile(r"\b(?:twice|two times) (?:daily|a day|per day)\b|(?<![\w.])b\.?i\.?d\.?(?![\w])"), "12"),
    (re.compile(r"\bthree times (?:daily|a day|per day)\b|(?<![\w.])t\.?i\.?d\.?(?![\w])"), "8"),
    (re.compile(r"\bfour times (?:daily|a day|per day)\b|(?<![\w.])q\.?i\.?d\.?(?![\w])"), "6"),
    (re.compile(r"\bevery other day\b|\balternate days\b|(?<![\w.])eod(?![\w])"), "48"),
    (re.compile(r"\bonce (?:weekly|a week|per week)\b|\bweekly\b|\bevery week\b"), "168"),
    (
        re.compile(
            r"\bonce (?:daily|a day|per day)\b|\bevery day\b|\bdaily\b"
            r"|(?<![\w.])s\.?i\.?d\.?(?![\w])|(?<![\w.])q\.?d\.?(?![\w])"
        ),
        "24",
    ),
)


def frequencies(key: str) -> list[Frequency]:
    found: list[Frequency] = []
    work = key
    for pattern, fixed in _FREQUENCY_PATTERNS:
        for m in pattern.finditer(work):
            if fixed is not None:
                hours = fixed
            elif m.lastindex == 2:
                hours = f"{int(m.group(1))}-{int(m.group(2))}"
            else:
                hours = str(int(m.group(1)))
            found.append(Frequency(hours, Span(m.start(), m.end())))
        work = blank(work, [f.span for f in found])
    return sorted(found, key=lambda f: f.span.start)


def parse_frequency(text: str) -> str | None:
    """The canonical interval of a free-text frequency such as "q8h" or "twice daily", if it has one."""
    found = frequencies(text.lower())
    return found[0].hours if len(found) == 1 else None


# ---------------------------------------------------------------- routes


@dataclass(frozen=True)
class RouteMention:
    route: str
    span: Span


_ROUTE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(rf"(?<![\w.])(?:{body})(?![\w])"))
    for name, body in (
        ("po", r"p\.o\.?|po|per os|orally|oral|by mouth"),
        ("iv", r"i\.v\.?|iv|intravenous(?:ly)?"),
        ("im", r"i\.m\.?|im|intramuscular(?:ly)?"),
        ("sc", r"s\.c\.?|sc|s/c|sq|subcut(?:aneous(?:ly)?)?"),
        ("topical", r"topical(?:ly)?"),
        ("ophthalmic", r"ophthalmic"),
        ("otic", r"otic|aural"),
        ("inhaled", r"inhaled|inhalation|nebuli[sz]ed"),
        ("rectal", r"rectal(?:ly)?|per rectum"),
        ("transdermal", r"transdermal(?:ly)?"),
        ("intranasal", r"intranasal(?:ly)?"),
    )
)

# Route values of the DoseStatement contract, in the same canonical form.
CONTRACT_ROUTES = {
    "PO": "po",
    "IV": "iv",
    "IM": "im",
    "SC": "sc",
    "topical": "topical",
    "ophthalmic": "ophthalmic",
    "otic": "otic",
    "inhaled": "inhaled",
    "rectal": "rectal",
    "transdermal": "transdermal",
    "intranasal": "intranasal",
}


def routes(key: str) -> list[RouteMention]:
    found: list[RouteMention] = []
    work = key
    for name, pattern in _ROUTE_PATTERNS:
        for m in pattern.finditer(work):
            found.append(RouteMention(name, Span(m.start(), m.end())))
        work = blank(work, [r.span for r in found])
    return sorted(found, key=lambda r: r.span.start)


# ---------------------------------------------------------------- quantities

_NUM = r"(?:\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:\.\d+)?|\.\d+)"
_BASE = r"mcg|μg|µg|ug|mg|ng|kg|g|ml|iu|i\.u\.|units?|u|meq|mmol|%"
_TIME = r"minutes?|mins?|hours?|hrs?|h|days?|d|weeks?|wks?|months?"
_DEN = r"kgs?|m2|m\^2|animals?|cats?|dogs?|days?|d|hours?|hrs?|h|minutes?|mins?"
_QUANTITY = re.compile(
    rf"(?<![\w.])(?P<low>{_NUM})(?:\s*(?:-|to)\s*(?P<high>{_NUM}))?\s*"
    rf"(?P<base>{_BASE}|{_TIME})(?![a-z])"
    rf"(?P<dens>(?:\s*/\s*(?:{_DEN})(?![a-z])|\s+per\s+(?:{_DEN})(?![a-z])|\s+kg-1(?![\d]))*)"
)
_BARE = re.compile(rf"(?<![\w.]){_NUM}(?![\w])")
_DEN_ITEM = re.compile(rf"(?:/|per)\s*({_DEN})(?![a-z])|kg-1")

_BASE_CANON = {
    "μg": "mcg",
    "µg": "mcg",
    "ug": "mcg",
    "i.u.": "iu",
    "unit": "u",
    "units": "u",
}
_TIME_CANON = {
    "minute": "min",
    "minutes": "min",
    "min": "min",
    "mins": "min",
    "hour": "h",
    "hours": "h",
    "hr": "h",
    "hrs": "h",
    "h": "h",
    "day": "day",
    "days": "day",
    "d": "day",
    "week": "week",
    "weeks": "week",
    "wk": "week",
    "wks": "week",
    "month": "month",
    "months": "month",
}
_DEN_CANON = {
    "kg": "kg",
    "kgs": "kg",
    "m2": "m2",
    "m^2": "m2",
    "animal": "animal",
    "animals": "animal",
    "cat": "animal",
    "cats": "animal",
    "dog": "animal",
    "dogs": "animal",
    **{k: v for k, v in _TIME_CANON.items() if k not in ("week", "weeks", "wk", "wks", "month", "months")},
}
# "kg" alone is a body weight, not an amount of drug.
_DOSE_BASES = frozenset({"mcg", "mg", "ng", "g", "ml", "iu", "u", "meq", "mmol"})

# Units of the DoseStatement contract, in the same canonical form.
CONTRACT_UNITS = {
    "mg/kg": "mg/kg",
    "mcg/kg": "mcg/kg",
    "mg/m2": "mg/m2",
    "mL/kg": "ml/kg",
    "IU/kg": "iu/kg",
    "mg/animal": "mg/animal",
    "mcg/animal": "mcg/animal",
    "mL/animal": "ml/animal",
}


@dataclass(frozen=True)
class Quantity:
    """A value or range with its canonical unit ("" for a bare number)."""

    low: Decimal
    high: Decimal | None
    unit: str
    span: Span

    @property
    def values(self) -> tuple[Decimal, Decimal | None]:
        return self.low, self.high

    @property
    def dose_like(self) -> bool:
        """An amount of drug (mass, volume or units), with or without a per-kg or per-animal basis."""
        return self.unit.split("/")[0] in _DOSE_BASES


def to_decimal(text: str) -> Decimal:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"not a number: {text!r}") from exc


def canonical_unit(base: str, denominators: list[str]) -> str:
    head = _TIME_CANON.get(base) or _BASE_CANON.get(base, base)
    return "/".join([head, *denominators])


def quantities(key: str) -> list[Quantity]:
    """Quantities with units, then bare numbers. Frequencies and routes must already be blanked out;
    use `extract` unless that has been done."""
    found: list[Quantity] = []
    for m in _QUANTITY.finditer(key):
        dens = [
            "kg" if item.group(0) == "kg-1" else _DEN_CANON[item.group(1)]
            for item in _DEN_ITEM.finditer(m.group("dens"))
        ]
        high = to_decimal(m.group("high")) if m.group("high") else None
        found.append(
            Quantity(to_decimal(m.group("low")), high, canonical_unit(m.group("base"), dens), Span(*m.span()))
        )
    rest = blank(key, [q.span for q in found])
    for m in _BARE.finditer(rest):
        found.append(Quantity(to_decimal(m.group(0)), None, "", Span(*m.span())))
    return sorted(found, key=lambda q: q.span.start)


@dataclass(frozen=True)
class ClinicalTokens:
    frequencies: tuple[Frequency, ...]
    routes: tuple[RouteMention, ...]
    quantities: tuple[Quantity, ...]

    @property
    def spans(self) -> list[Span]:
        return [
            *(f.span for f in self.frequencies),
            *(r.span for r in self.routes),
            *(q.span for q in self.quantities),
        ]


def extract(key: str) -> ClinicalTokens:
    """Frequencies, then routes, then quantities, each pass blanking what the earlier ones found."""
    freqs = frequencies(key)
    work = blank(key, [f.span for f in freqs])
    found_routes = routes(work)
    work = blank(work, [r.span for r in found_routes])
    return ClinicalTokens(tuple(freqs), tuple(found_routes), tuple(quantities(work)))


# ---------------------------------------------------------------- species

_SPECIES_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (name, re.compile(rf"\b(?:{body})\b"))
    for name, body in (
        ("rodent", r"guinea pigs?|rodents?|rats?|mice|mouse|hamsters?|gerbils?|chinchillas?"),
        ("dog", r"dogs?|canines?|pupp(?:y|ies)|bitch(?:es)?"),
        ("cat", r"cats?|felines?|kittens?"),
        ("horse", r"horses?|equines?|pon(?:y|ies)|foals?"),
        ("cattle", r"cattle|bovines?|cows?|calf|calves"),
        ("sheep", r"sheep|ovines?|lambs?"),
        ("goat", r"goats?|caprines?"),
        ("pig", r"pigs?|swine|porcines?|piglets?"),
        ("rabbit", r"rabbits?|lagomorphs?"),
        ("ferret", r"ferrets?"),
        ("bird", r"birds?|avian|parrots?|budgerigars?"),
        ("reptile", r"reptiles?|snakes?|lizards?|tortoises?|turtles?"),
        ("human", r"humans?|people"),
    )
)


@dataclass(frozen=True)
class SpeciesMention:
    species: str
    span: Span


@dataclass(frozen=True)
class SpeciesGroup:
    """Species named together ("Dogs, Cats"), and whether they head a line ("Dogs, Cats:")."""

    species: frozenset[str]
    span: Span
    heading: bool


def species_mentions(key: str) -> list[SpeciesMention]:
    found: list[SpeciesMention] = []
    work = key
    for name, pattern in _SPECIES_PATTERNS:
        for m in pattern.finditer(work):
            found.append(SpeciesMention(name, Span(m.start(), m.end())))
        work = blank(work, [s.span for s in found])
    return sorted(found, key=lambda s: s.span.start)


_GROUP_JOIN = re.compile(r"^[\s,/&]*(?:and|or|&)?[\s,/&]*$")
_HEADING_BEFORE = re.compile(r"(?:^|\n)[ \-*•·]*$")
_HEADING_AFTER = re.compile(r"^\s*:")


def species_groups(text: str, key: str) -> list[SpeciesGroup]:
    """Group adjacent species mentions. `text` is the normalised text (it still has its line breaks)."""
    mentions = species_mentions(key)
    groups: list[list[SpeciesMention]] = []
    for mention in mentions:
        if groups and _GROUP_JOIN.match(key[groups[-1][-1].span.end : mention.span.start]):
            groups[-1].append(mention)
        else:
            groups.append([mention])
    out: list[SpeciesGroup] = []
    for group in groups:
        start, end = group[0].span.start, group[-1].span.end
        heading = bool(_HEADING_BEFORE.search(text[:start]) and _HEADING_AFTER.match(text[end:]))
        out.append(SpeciesGroup(frozenset(m.species for m in group), Span(start, end), heading))
    return out


# ---------------------------------------------------------------- clauses

_ABBREVIATION = re.compile(r"(?<![a-z])(?:[a-z]\.){2,}")
_CLAUSE_END = re.compile(r"[.!?](?=\s|$)|[;\n]")


def clauses(text: str) -> list[Span]:
    """Clause spans of normalised text: split at ; and line breaks, and at . ! ? before a space.

    Dots inside abbreviations such as "p.o." or "e.g." do not end a clause.
    """
    lowered = text.lower()
    masked = list(lowered)
    for m in _ABBREVIATION.finditer(lowered):
        for i in range(m.start(), m.end()):
            if masked[i] == ".":
                masked[i] = "x"
    flat = "".join(masked)
    spans: list[Span] = []
    start = 0
    for m in _CLAUSE_END.finditer(flat):
        if m.start() > start:
            spans.append(Span(start, m.start()))
        start = m.end()
    if start < len(text):
        spans.append(Span(start, len(text)))
    return [s for s in spans if text[s.start : s.end].strip()]


# ---------------------------------------------------------------- negation and avoid cues

_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
_NEGATIONS = frozenset({"not", "no", "never", "none", "nothing", "cannot", "without", "neither", "nor"})
_AVOID = re.compile(r"^(?:avoid\w*|contraindicat\w*|prohibit\w*|unsafe)$")


def cue_words(key: str) -> list[tuple[str, Span]]:
    """Negation and avoid-type words, except a label such as "Contraindications:"."""
    out: list[tuple[str, Span]] = []
    for m in _WORD.finditer(key):
        word = m.group(0)
        if not (word in _NEGATIONS or word.endswith("n't") or _AVOID.match(word)):
            continue
        if key[m.end() : m.end() + 1] == ":":
            continue
        out.append((word, Span(m.start(), m.end())))
    return out


def polarity(key: str) -> int:
    """1 if the text forbids or denies (an odd number of negations, XOR an avoid-type word), else 0.

    "do not use" and "contraindicated" are 1; "not contraindicated" is 0. "neither ... nor" counts once.
    """
    words = [w for w, _ in cue_words(key)]
    if "neither" in words:
        words = [w for w in words if w != "nor"]
    negations = sum(1 for w in words if w in _NEGATIONS or w.endswith("n't"))
    avoid = any(_AVOID.match(w) for w in words)
    return (negations % 2) ^ int(avoid)


# ---------------------------------------------------------------- content words

_STOPWORD_TEXT = """
    the and for are but you all any can had her was one our out has him his how its may new now old see
    two who did get use with this that from they been have more will them then than when which their
    there these those would could should also into such some most other often usually both each while
    being were does about after before must might shall upon via per every each
    dose doses dosed dosing dosage dosages given give gives giving administer administered administering
    administration receive receives received receiving used using uses recommended recommend
"""
_STOPWORDS = frozenset(_STOPWORD_TEXT.split())


def stem(word: str) -> str:
    """Crude singular form so "animals" matches "animal"."""
    if len(word) > 3 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("es") and not word.endswith("ses"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def content_words(key: str) -> set[str]:
    """Stemmed words of three or more letters, without stopwords and without negation cues."""
    cues = {span.start for _, span in cue_words(key)}
    words: set[str] = set()
    for m in _WORD.finditer(key):
        word = m.group(0)
        if m.start() in cues or len(word) < 3 or word in _STOPWORDS:
            continue
        words.add(stem(word))
    return words
