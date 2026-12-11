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


_PER_DAY = r"[ -](?:daily|a day|per day)"
_PER_WEEK = r"[ -](?:weekly|a week|per week)"
_INTERVAL = re.compile(
    r"(?:(?<![\w.])q\s?|\bevery\s+)(?P<low>\d+)(?:\s?(?:-|to)\s?(?P<high>\d+))?\s?"
    r"(?P<unit>h|hr|hrs|hours?|d|days?|wks?|weeks?|months?)(?![a-z])"
)
_UNIT_HOURS = {"h": 1, "d": 24, "w": 168, "m": 720}
_TIMES_A_DAY = re.compile(rf"\b(?P<low>\d+)\s?(?:-|to)\s?(?P<high>\d+)\s?(?:times|x){_PER_DAY}\b")
# A plain "daily" or "weekly" counts only when nothing like "6 times" comes before it.
_FIXED_FREQUENCIES: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(body), hours)
    for body, hours in (
        (rf"\b(?:twice|two times|2 ?times|2 ?x){_PER_DAY}\b|(?<![\w.])b\.?i\.?d\.?(?![\w])", "12"),
        (rf"\b(?:three times|3 ?times|3 ?x){_PER_DAY}\b|(?<![\w.])t\.?i\.?d\.?(?![\w])", "8"),
        (rf"\b(?:four times|4 ?times|4 ?x){_PER_DAY}\b|(?<![\w.])q\.?i\.?d\.?(?![\w])", "6"),
        (r"\bevery (?:other|second) day\b|\balternate days\b|(?<![\w.])eod(?![\w])", "48"),
        (rf"\b(?:twice|two times|2 ?times|2 ?x){_PER_WEEK}\b", "84"),
        (rf"\b(?:three times|3 ?times|3 ?x){_PER_WEEK}\b", "56"),
        (r"\bevery (?:other|second) week\b|\bfortnightly\b", "336"),
        (rf"\bonce{_PER_WEEK}\b|(?<!times )\bweekly\b|\bevery week\b", "168"),
        (r"\b(?:once )?monthly\b|\bonce a month\b|\bevery month\b", "720"),
        (
            rf"\bonce{_PER_DAY}\b|\bevery day\b|(?<!times )\bdaily\b"
            r"|(?<![\w.])s\.?i\.?d\.?(?![\w])|(?<![\w.])q\.?d\.?(?![\w])",
            "24",
        ),
    )
)


def frequencies(key: str) -> list[Frequency]:
    found: list[Frequency] = []
    for m in _INTERVAL.finditer(key):
        each = _UNIT_HOURS[m.group("unit")[0]]
        ends = [str(int(n) * each) for n in m.group("low", "high") if n]
        found.append(Frequency("-".join(ends), Span(*m.span())))
    work = blank(key, [f.span for f in found])
    for m in _TIMES_A_DAY.finditer(work):
        found.append(Frequency(f"{m.group('low')}-{m.group('high')} a day", Span(*m.span())))
    for pattern, hours in _FIXED_FREQUENCIES:
        work = blank(work, [f.span for f in found])
        found += [Frequency(hours, Span(*m.span())) for m in pattern.finditer(work)]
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
        ("transmucosal", r"oral transmucosal|transmucosal(?:ly)?|otm|sublingual(?:ly)?|sl|buccal(?:ly)?"),
        ("io", r"i\.o\.?|io|intraosseous(?:ly)?"),
        ("ip", r"i\.p\.?|ip|intraperitoneal(?:ly)?"),
        ("epidural", r"epidural(?:ly)?"),
        ("intraarticular", r"intra-?articular(?:ly)?"),
        ("intratracheal", r"intratracheal(?:ly)?"),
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
_ANY_DEN = r"(?:\d+\s*)?(?:m\^2|[a-z]+\d?)(?![\w])"
_QUANTITY = re.compile(
    rf"(?<![\w.])(?P<low>{_NUM})(?:\s*(?:-|to)\s*(?P<high>{_NUM}))?\s*"
    rf"(?P<base>{_BASE}|{_TIME})(?![a-z])"
    # Any denominator counts, known or not, so "10 mg/ml" is never read as "10 mg".
    rf"(?P<dens>(?:\s?/\s?{_ANY_DEN}|\s+per\s+{_ANY_DEN}|\s+kg-1(?![\d]))*)"
)
_BARE = re.compile(rf"(?<![\w.]){_NUM}(?![\w])")
_DEN_ITEM = re.compile(rf"(?:/|per)\s*({_ANY_DEN})|kg-1")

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
            "kg" if item.group(0) == "kg-1" else _DEN_CANON.get(item.group(1), item.group(1).replace(" ", ""))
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


# A number that lost a character on its way out of a PDF or a model: "0.20.6" (was 0.2-0.6), or a hidden
# control character next to a number or unit ("1 <0x12>g/kg", was mcg and reads as g).
_CONTROL = r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd]"
_DAMAGED = re.compile(rf"\d\.\d+\.\d|\d\s?{_CONTROL}|{_CONTROL}\s?(?:\d|m?c?g\b|m?l\b)")
# A dose unit with no number the extractor could read: "O.5 mg/kg" with a letter O.
_UNIT_ALONE = re.compile(r"(?<![a-z])(?:mcg|μg|µg|ug|mg|ng|g|ml|iu)/(?:kg|m2|lb)\b")


def unreadable_number(key: str) -> bool:
    """True if a number or unit in the text is damaged, so what it says cannot be trusted."""
    return _DAMAGED.search(key) is not None


# A number written so that only part of it is read: "1/2 mg" (or a half sign), "0,5 mg", "0. 5 mg".
_PART_READ = re.compile(r"\d\s?[/\u2044]\s?\d|\d[,\u00b7]\d(?!\d\d(?!\d))|\b0\.\s+\d")


def part_read_number(key: str) -> bool:
    return _PART_READ.search(key) is not None


def unit_without_number(key: str) -> bool:
    return _UNIT_ALONE.search(blank(key, extract(key).spans)) is not None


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
        ("cat", r"cats?|felines?|kittens?|queens?|tomcats?"),
        ("horse", r"horses?|equines?|pon(?:y|ies)|foals?|mares?|stallions?|geldings?|fill(?:y|ies)|colts?"),
        ("cattle", r"cattle|bovines?|cows?|calf|calves|heifers?|steers?"),
        ("sheep", r"sheep|ovines?|lambs?|ewes?"),
        ("goat", r"goats?|caprines?"),
        ("pig", r"pigs?|swine|porcines?|piglets?|sows?|boars?|hogs?"),
        ("rabbit", r"rabbits?|lagomorphs?"),
        ("ferret", r"ferrets?"),
        ("bird", r"birds?|avian|parrots?|budgerigars?|poultry|chickens?|hens?|ducks?|turkeys?"),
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
    """Species named together ("Dogs, Cats"), and whether a colon makes them a heading ("Dogs, Cats:")."""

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
_HEADING_AFTER = re.compile(r"^(?:\s*\([^()]{0,40}\))?\s*:")


def species_groups(text: str, key: str) -> list[SpeciesGroup]:
    """Group adjacent species mentions. `text` is the normalised text."""
    mentions = species_mentions(key)
    groups: list[list[SpeciesMention]] = []
    for mention in mentions:
        gap = key[groups[-1][-1].span.end : mention.span.start] if groups else ""
        if groups and len(gap) <= 20 and _GROUP_JOIN.match(gap):
            groups[-1].append(mention)
        else:
            groups.append([mention])
    out: list[SpeciesGroup] = []
    for group in groups:
        start, end = group[0].span.start, group[-1].span.end
        heading = _HEADING_AFTER.match(text[end:]) is not None
        out.append(SpeciesGroup(frozenset(m.species for m in group), Span(start, end), heading))
    return out


# ---------------------------------------------------------------- clauses

_ABBREVIATION = re.compile(r"(?<![a-z])(?:[a-z]\.){2,}")
# PDF bullets come out as a lone "r" or a bullet sign.
_CLAUSE_END = re.compile(r"[.!?](?=\s|$)|[;\n•▪●◦\x07]|(?<=\s)r(?=\s)")
# Section headings that textbooks run into the text in capitals. A clause ends before one.
SECTION_HEADING = re.compile(
    r"\b(?:CONTRAINDICATIONS?|PRECAUTIONS|POSSIBLE INTERACTIONS|ALTERNATIVE DRUGS?|MEDICATIONS|DRUG\(S\)"
    r"|SIGNS|SIGNALMENT|DIAGNOSIS|DIFFERENTIAL DIAGNOSIS|TREATMENT|CAUSES|RISK FACTORS|FOLLOW-UP"
    r"|PATIENT MONITORING|PREVENTION|MISCELLANEOUS|BASICS|DEFINITION|PATHOPHYSIOLOGY|DOSES|IMAGING)\b"
)


def clauses(text: str) -> list[Span]:
    """Clause spans of normalised text: split at ; line breaks and bullets, at . ! ? before a space, and
    before a section heading in capitals.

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
    cuts = [m.span() for m in _CLAUSE_END.finditer(flat)]
    cuts += [(m.start(), m.start()) for m in SECTION_HEADING.finditer(text)]
    for cut_start, cut_end in sorted(cuts):
        if cut_start > start:
            spans.append(Span(start, cut_start))
        start = max(start, cut_end)
    if start < len(text):
        spans.append(Span(start, len(text)))
    return [s for s in spans if text[s.start : s.end].strip()]


# ---------------------------------------------------------------- negation and avoid cues

_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
_NEGATIONS = frozenset({"not", "no", "never", "none", "nothing", "cannot", "without", "neither", "nor"})
_AVOID = re.compile(r"^(?:avoid(?:s|ed|ing)?|contraindicat\w*|prohibit\w*|unsafe)$")


def cue_words(key: str) -> list[tuple[str, Span]]:
    """Negation and avoid-type words, except a label such as "Contraindications:" ("No
    contraindications:" counts, because the "no" turns it round)."""
    out: list[tuple[str, Span]] = []
    for m in _WORD.finditer(key):
        word = m.group(0)
        if not (word in _NEGATIONS or word.endswith("n't") or _AVOID.match(word)):
            continue
        if key[m.end() : m.end() + 1] == ":" and not out:
            continue
        out.append((word, Span(m.start(), m.end())))
    return out


def polarity(key: str) -> int:
    """1 if the text forbids or denies (an odd number of negations, XOR an avoid-type word), else 0.

    "do not use" and "contraindicated" are 1; "not contraindicated" is 0. "nor" carries on a negation, so
    "not ... nor" and "neither ... nor" count once.
    """
    words = [w for w, _ in cue_words(key) if w != "nor"]
    negations = sum(1 for w in words if w in _NEGATIONS or w.endswith("n't"))
    avoid = any(_AVOID.match(w) for w in words)
    return (negations % 2) ^ int(avoid)


def negated_words(key: str, reach: int = 3) -> list[set[str]]:
    """For each cue, the few content words after it: roughly, what it negates."""
    out = []
    for _, span in cue_words(key):
        words: list[str] = []
        for m in _WORD.finditer(key, span.end):
            found = content_words(m.group(0))
            words += [w for w in found if w not in words]
            if len(words) >= reach:
                break
        out.append(set(words))
    return out


_LABEL = re.compile(r"^\s*([a-z][a-z /()&,-]{2,60}):")
_NEW_SECTION = re.compile(
    r"\b(?:dos(?:e|es|age)|adverse|side effects?|interactions?|indications?|uses?|action|handling"
    r"|formulations?|precautions?|signs|diagnosis|treatment|therapy|monitoring|medications?|causes)\b"
)


def forbidding_scope(text: str, spans: list[Span]) -> list[bool]:
    """For each clause, whether it sits under a heading that forbids, such as "Contraindications:" or
    "Do not give to:". The scope runs on until a heading that clearly starts another subject.
    """
    flags: list[bool] = []
    active = False
    for span in spans:
        part = text[span.start : span.end].strip()
        low = part.lower()
        label = _LABEL.match(low)
        lead_in = label.group(1) if label else (low if low.endswith(":") else "")
        section = SECTION_HEADING.match(part)
        bare = low.startswith("contraindication") and (section or " " not in low)
        if bare or (lead_in and polarity(lead_in)):
            active = True
        elif section or (label and _NEW_SECTION.search(lead_in)):
            active = False
        flags.append(active)
    return flags


_STATEMENT = re.compile(r"\b(?:may|can|should|must|will|is|are|was|were|has|have)\b")


def permits(key: str) -> bool:
    """True if the clause is a full sentence with no negation, such as "It may be given with food"."""
    return not cue_words(key) and _STATEMENT.search(key) is not None


_CONTRAST = re.compile(r"\b(?:but|although|though|however|whereas|while|because|since|as there)\b")


def mixed_polarity(key: str) -> bool:
    """True if the clause both negates and contrasts ("not weekly, but daily"), so which half a claim
    repeats cannot be told by code."""
    return bool(cue_words(key)) and _CONTRAST.search(key) is not None


# ---------------------------------------------------------------- dose qualifiers

_QUALIFIERS = {
    "loading": re.compile(r"\bloading\b"),
    "maximum": re.compile(r"\b(?:max|maximum|maximal)\b"),
    "initial": re.compile(r"\b(?:initial|initially|starting)\b"),
    "maintenance": re.compile(r"\bmaintenance\b"),
    "young": re.compile(r"\b(?:pupp(?:y|ies)|kittens?|neonat\w*|juveniles?|pa?ediatric)\b"),
}


def qualifiers(key: str) -> frozenset[str]:
    """Words that limit what a dose is for. A claim that leaves one out changes the dose's meaning."""
    return frozenset(name for name, pattern in _QUALIFIERS.items() if pattern.search(key))


# Words that limit or turn round a whole statement. A claim must keep any its source clause has.
_LIMITS = {
    "only": re.compile(r"\bonly\b"),
    "unless": re.compile(r"\b(?:unless|except(?:ing)?|excluding|until)\b"),
    "rarely": re.compile(r"\b(?:rarely|seldom|infrequently|unlikely|little|few)\b"),
    "fails": re.compile(r"\b(?:fails?|failed|lacks?|lacking)\b"),
    "instead": re.compile(r"\b(?:instead of|rather than)\b"),
    "stop": re.compile(r"\b(?:withdraw\w*|discontinu\w*|stop(?:ped|ping)?)\b"),
    "toxic": re.compile(r"\b(?:toxic\w*|lethal|fatal|overdos\w*|ld ?50)\b"),
    "divided": re.compile(r"\bdivided\b"),
    "infusion": re.compile(r"\b(?:infusions?|infused|cri)\b"),
    "diluted": re.compile(r"\bdilut(?:e|ed|ing|ion)\b"),
}


def limits(key: str) -> frozenset[str]:
    return frozenset(name for name, pattern in _LIMITS.items() if pattern.search(key))


_COMPARATOR = re.compile(
    r"(?:(?P<less>[<\u2264]|\b(?:up to|less than|under|below|at most))"
    r"|(?P<more>[>\u2265]|\b(?:more than|greater than|over|above|at least)))"
    rf"\s*=?\s*(?P<number>{_NUM})"
)


@dataclass(frozen=True)
class Comparison:
    """ "<10" or "more than 10": a number that is a limit, not a value."""

    sign: str
    number: Decimal
    span: Span  # the sign only


def comparisons(key: str) -> list[Comparison]:
    return [
        Comparison(
            "<" if m.group("less") else ">",
            to_decimal(m.group("number")),
            Span(m.start(), m.start("number")),
        )
        for m in _COMPARATOR.finditer(key)
    ]


# ---------------------------------------------------------------- content words

# Words that can change a claim's meaning ("before", "most", "two", "must") are not stopwords.
_STOPWORD_TEXT = """
    the and for are you all any can had her was our out has him his how its may now see
    who did get use with this that from they been have will them then when which their
    there these those would could should also into such some other often usually each while
    being were does about might shall upon via per every
    dose doses dosed dosing dosage dosages given give gives giving administer administered administering
    administration receive receives received receiving used using uses recommended recommend
    described describe describes listed lists list reported reports stated states noted include includes
    included including
"""
_STOPWORDS = frozenset(_STOPWORD_TEXT.split())


def stem(word: str) -> str:
    """Crude base form, so "animals" matches "animal" and "causing" matches "caused"."""
    if len(word) > 3 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("es") and not word.endswith("ses"):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    for ending in ("ing", "ed", "ly"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            word = word[: -len(ending)]
            break
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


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
