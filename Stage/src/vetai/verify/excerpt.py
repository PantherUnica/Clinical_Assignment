"""The book's own words for a claim (decision P1-D8).

A verified claim only points at a place in a passage. What the vet reads is the passage's whole sentence,
with the heading it stands under, copied from the original text. When code is unsure where a sentence
starts, it shows more; when it cannot show enough, it shows nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from vetai.contracts import Claim, Species
from vetai.contracts.verification import RejectReason
from vetai.text import match_key, normalise
from vetai.text.clinical import (
    SECTION_HEADING,
    Span,
    cue_words,
    extract,
    limits,
    species_mentions,
    stem,
    unreadable_number,
)
from vetai.verify.prepare import PreparedPassage, find_quote

MAX_CHARS = 1_200

# ---------------------------------------------------------------- sentences

_STOP = re.compile(r"[.!?][)\"']?(?=\s+[\"'(]?[A-Z])")
# What a sentence may end with. Anything else, such as "p.o" or "Fig", is taken for an abbreviation, so
# the sentence runs on and more is shown.
_LAST_WORD = re.compile(
    r"(?:.*[a-z]{3,}|PO|IV|IM|SC|SQ|mg|mcg|ml|kg|.*/(?:kg|m2|h|day|cat|dog)|q\d+(?:-\d+)?h|\d[\d.]*(?:mg|ml|kg|%))"
    r"[)\"']*"
)
_ABBREVIATIONS = frozenset(
    [
        "approx",
        "max",
        "min",
        "etc",
        "fig",
        "figs",
        "inj",
        "tab",
        "tabs",
        "cap",
        "caps",
        "sol",
        "conc",
        "amp",
        "spp",
        "resp",
        "temp",
        "incl",
        "esp",
        "vol",
        "chap",
        "contraind",
        "preg",
        "lact",
    ]
)
_BULLET = re.compile(r"(?<=\s)r(?=\s)|[•▪●◦\x07]|\n\s*[-*](?=\s)")
# A sentence that leans on the one before it, such as "It must not ..." or "(Do not use in collies.)".
_LEANS = re.compile(
    r"[\s(\"']*(?:It|This|That|These|Those|They|Such|However|Therefore|Thus|Also|But|Instead|Otherwise"
    r"|Alternatively|In addition|In these|In this|In such|If so|If not|If this|Except|Unless|Only)\b",
    re.IGNORECASE,
)
# A sentence beside the quote that warns: it may be about the quote, so it is shown too.
_WARN = re.compile(
    r"contra-?\s?indicat|toxic|overdos|lethal|fatal|ld ?50|warning|precaution|caution|danger|\bdeaths?\b"
    r"|\bdie[sd]?\b|obsolete|poison|harm|unsafe|adverse|side effect|withh|discontinu|\bstop\b|withdraw"
    r"|banned|\binstead\b|alternativ|\bexcept\b"
)
# A heading that turns round everything under it.
_WARN_HEAD = re.compile(
    r"contra-?\s?indicat|toxic|overdos|\bld ?50|warning|precaution|adverse|side effects?|poison"
)
_FINISHED = re.compile(r"[.!?][)\]\"'\N{RIGHT DOUBLE QUOTATION MARK}]*\s*$")
_BRACKETED = re.compile(r"\[[^\]a-z]*\d[^\]a-z]*\]", re.IGNORECASE)
# A section of a book that is not a drug's name, so it does not say which drug a dose is for.
_NOT_A_DRUG = re.compile(r"\s*(?:chapter\b|\d)", re.IGNORECASE)


def warns(text: str) -> bool:
    """True if the text warns, forbids or limits, in any wording the code knows."""
    key = match_key(normalise(text).text)
    return bool(_WARN.search(key) or cue_words(key) or limits(key))


# ---------------------------------------------------------------- headings

_HEADING = re.compile(
    r"(?:(?<=\s)|^)[A-Z][A-Za-z /()&,-]{2,60}:(?=\s)"  # "Contraindications:", "Dogs, cats:"
    r"|(?m:^[^\n.!?:;]{3,60}$)(?=\n)"  # a short line on its own
    rf"|{SECTION_HEADING.pattern}"
)


@dataclass(frozen=True)
class Excerpt:
    """Text to show, or the reason nothing may be shown."""

    text: str = ""
    reason: RejectReason | None = None


def _sentence_starts(text: str) -> list[int]:
    starts = [0]
    for m in _STOP.finditer(text):
        words = text[max(0, m.start() - 40) : m.start()].split()
        last = words[-1] if words else ""
        if text[m.start()] != "." or (
            _LAST_WORD.fullmatch(last) and last.strip("()\"'").lower() not in _ABBREVIATIONS
        ):
            starts.append(m.end())
    return starts


def book_words(prepared: PreparedPassage, claim: Claim, asked: Species | None = None) -> Excerpt:
    """The whole sentence (or sentences) the claim's quote is in, with its heading."""
    text = prepared.norm.text
    place = find_quote(prepared, claim.quote)
    if place is None:
        return Excerpt(reason=RejectReason.QUOTE_NOT_FOUND)
    if prepared.has_instructions:
        return Excerpt(reason=RejectReason.INSTRUCTION_IN_SOURCE)

    starts = _sentence_starts(text)
    sentences = list(zip(starts, [*starts[1:], len(text)], strict=True))
    first = max(i for i, (a, _) in enumerate(sentences) if a <= place.start)
    last = max(i for i, (a, _) in enumerate(sentences) if a < place.end)

    start = sentences[first][0]
    for m in SECTION_HEADING.finditer(text, start, place.start + 1):
        if not warns(text[start : m.start()]):
            start = m.start()  # a section heading in capitals ends whatever came before it
    if start == sentences[first][0]:
        # Neighbours that lean on the sentence, or warn, are shown with it.
        while first > 0 and (
            _LEANS.match(text[sentences[first][0] :]) or warns(text[slice(*sentences[first - 1])])
        ):
            first -= 1
        start = sentences[first][0]
    while last + 1 < len(sentences):
        following = text[slice(*sentences[last + 1])]
        if not (_LEANS.match(following) or warns(following)):
            break
        last += 1
    end = sentences[last][1]

    # Everything under "Toxic doses:" or "Contraindications" is shown with it.
    head = max((m.start() for m in _WARN_HEAD.finditer(prepared.key, 0, place.start)), default=None)
    if head is not None:
        later = [
            m
            for m in SECTION_HEADING.finditer(text, head, place.start)
            if not _WARN_HEAD.search(match_key(m.group(0)))
        ]
        if not later:
            start = min(start, max(a for a, _ in sentences if a <= head))

    # A dose is shown with everything back to the species it stands under.
    if holds_a_dose(prepared.key[start:end]) and not species_mentions(prepared.key[start:end]):
        before = [m.span.start for m in species_mentions(prepared.key[:start])]
        if not before:
            return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)
        # A heading in between may be for a species the code does not know ("Hens:").
        if any(before[-1] < m.start() for m in _HEADING.finditer(text, 0, place.start)):
            return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)
        start = max(a for a, _ in sentences if a <= before[-1])

    # A dose whose drug the words shown do not name may belong to a drug named earlier. It is shown only
    # with everything before it, and only if that is doses for other species of the same drug.
    if holds_a_dose(text[start:end]):
        drug = _drug(prepared, claim)
        if drug is None:
            return Excerpt(reason=RejectReason.DRUG_NOT_IN_SOURCE)
        if not re.search(rf"\b{re.escape(drug)}\b", prepared.key[start:end]):
            earlier = [text[a:b] for a, b in sentences if b <= max(place.start, start)]
            if not all(_names_species(sentence.partition(":")) for sentence in earlier):
                return Excerpt(reason=RejectReason.DRUG_NOT_IN_SOURCE)
            start = 0

    cut = ""
    bullet = _BULLET.search(text, place.end, end)
    if end - start > MAX_CHARS and bullet:
        if warns(text[bullet.start() : end]):
            return Excerpt(reason=RejectReason.NO_CLEAR_CONTEXT)
        end, cut = bullet.start(), " …"
    if end - start > MAX_CHARS or (start == 0 and (not text[0].isupper() or _LEANS.match(text))):
        return Excerpt(reason=RejectReason.NO_CLEAR_CONTEXT)
    if end == len(text) and not _FINISHED.search(text):
        return Excerpt(reason=RejectReason.NO_CLEAR_CONTEXT)  # the passage stops in mid-sentence

    spans = [*_headings(text, start, place), Span(start, end)]
    shown = " … ".join(_original(prepared, span) for span in spans) + cut
    key = match_key(normalise(shown).text)
    if _BRACKETED.search(shown):
        return Excerpt(reason=RejectReason.UNCITED)  # it would read as one of the answer's own markers
    if unreadable_number(key):
        return Excerpt(reason=RejectReason.UNREADABLE_NUMBER)
    named = {m.species for m in species_mentions(key)}
    if holds_a_dose(key) and asked is None:
        return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)  # no dose without a confirmed species
    if len(key.split()) < 4 and not holds_a_dose(key):
        return Excerpt(reason=RejectReason.NO_CLEAR_CONTEXT)  # "Renal disease." says nothing by itself
    if not named and asked is not None:
        # Nothing here names a species: the last one named before may be another one.
        before_species = [m.species for m in species_mentions(prepared.key[:start])]
        if before_species and before_species[-1] != asked.value:
            return Excerpt(reason=RejectReason.SPECIES_MISMATCH)
    if named and asked is not None and asked.value not in named:
        return Excerpt(reason=RejectReason.SPECIES_MISMATCH)
    return Excerpt(text=shown)


def _drug(prepared: PreparedPassage, claim: Claim) -> str | None:
    """The first word of the drug a dose is for: the claim's own field, or the section's name."""
    section = prepared.passage.section or ""
    if claim.dose is not None:
        name = claim.dose.drug
    elif _NOT_A_DRUG.match(section):
        return None
    else:
        name = section
    word = re.search(r"[a-z]{4,}", match_key(normalise(name).text))
    return word.group(0) if word else None


def _names_species(label: tuple[str, str, str]) -> bool:
    return label[1] == ":" and bool(species_mentions(match_key(label[0])))


def _headings(text: str, start: int, place: Span) -> list[Span]:
    """Headings the sentence stands under that it does not hold itself: the last one before it and, if that
    one only names a species ("Cats:"), the last one before it that does not ("Contraindications:")."""
    subject: list[Span] = []
    species: list[Span] = []
    for m in reversed([m for m in _HEADING.finditer(text) if m.start() <= place.start]):
        names_species = bool(species_mentions(match_key(m.group(0))))
        found = species if names_species else subject
        if not found:
            found.append(Span(m.start(), m.end()))
        if subject:
            break
    return sorted((s for s in subject + species if s.start < start), key=lambda s: s.start)


def _original(prepared: PreparedPassage, span: Span) -> str:
    start, end = prepared.norm.original_span(span.start, span.end)
    return " ".join(prepared.passage.text[start:end].split())


_COUNTED = re.compile(
    r"\b(?:tab(?:let)?s?|cap(?:sule)?s?|drops?|puffs?|sprays?|pipettes?|spot-?ons?|patch(?:es)?"
    r"|(?:milli|micro)?grams?|millilit(?:er|re)s?|units?|vials?|ampoules?|ampules?|syringes?|cc"
    r"|per kg|per kilogram)\b|/\s?kg\b|\d\s?-?\s?(?:mg|mcg|g|ml|iu)\b|\d\s?%"
)


def holds_a_dose(text: str) -> bool:
    """True if the text gives an amount of a drug, in any wording the code knows."""
    key = match_key(normalise(text).text)
    return any(q.dose_like for q in extract(key).quantities) or _COUNTED.search(key) is not None


# ---------------------------------------------------------------- what must be quoted

# Anything about a dose, a warning or what to do. Deliberately wide: the cost of a wrong match is a
# quotation where a rewording would have done.
_RISK = re.compile(
    r"[^\x00-\x7f]|[\d<>=+%]|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|half|double|twice|once|daily"
    r"|hourly|weekly|monthly|oral|animals?|patients?|breeds?|myth|die[ds]?|may|can|could|must|should|use[ds]?"
    r"|gives?n?|safe|safely)\b"
    r"|\b(?:dos(?:e|ing|age)|tablet|capsule|drop|intra|inject|infus|warn|caution|danger|death|dead|fatal|toxi"
    r"|lethal|risk|adverse|side effect|contra|withh|withdr|stop|discontinu|avoid|never|only|unless|except"
    r"|until|recommend|advis|pregnan|lactat|neonat|hypersens|overdos|harm|kill|poison|emergenc|administ"
    r"|treat|indicat|suitab|prescri|effective|tolerat|myth)"
)


def must_be_quoted(text: str) -> bool:
    """True if the text touches a dose, a species or a warning, so only the book's words may be shown."""
    key = match_key(normalise(text).text)
    return bool(_RISK.search(key) or cue_words(key) or limits(key) or species_mentions(key))


_LINKING = frozenset({"a", "an", "the", "is", "are", "was", "were", "of", "it", "that", "which"})


def same_words(a: str, b: str) -> bool:
    """True if both texts have the same words in the same order, apart from linking words."""
    return _words(a) == _words(b)


def _words(text: str) -> list[str]:
    found = re.findall(r"[^\W_]+", match_key(normalise(text).text))
    return [stem(w) for w in found if w not in _LINKING]
