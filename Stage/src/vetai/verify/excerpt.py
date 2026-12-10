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
# A sentence that leans on the one before it.
_LEANS = re.compile(
    r"(?:It|This|That|These|Those|They|Such|However|Therefore|Thus|Also|But|Instead|Otherwise|Alternatively"
    r"|In addition|In these|In this|In such|If so|If not|Except|Unless|Do not|Not|No|Never|Avoid"
    r"|Contraindicated|Caution|Warning|Only|Withhold|Stop)\b"
)
_FINISHED = re.compile(r"[.!?:;)\]\"'\u201d]\s*$")
_BRACKETED = re.compile(r"\[[\d\s,\-]+\]")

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
    first = max(i for i, s in enumerate(starts) if s <= place.start)
    while first > 0 and _LEANS.match(text[starts[first] :].lstrip()):
        first -= 1
    start = starts[first]
    for m in SECTION_HEADING.finditer(text, start, place.start + 1):
        start = m.start()  # a section heading in capitals ends whatever came before it

    after = [s for s in starts if s >= place.end]
    while after and _LEANS.match(text[after[0] :].lstrip()):
        after.pop(0)  # "Do not give it to cats." belongs with the sentence before
    end = after[0] if after else len(text)

    # A dose is shown with everything back to the species it stands under.
    if _holds_a_dose(prepared.key[start:end]) and not species_mentions(prepared.key[start:end]):
        before = [m.span.start for m in species_mentions(prepared.key[:start])]
        if not before:
            return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)
        # A heading in between may be for a species the code does not know ("Hens:").
        if any(before[-1] < m.start() for m in _HEADING.finditer(text, 0, place.start)):
            return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)
        start = max(s for s in starts if s <= before[-1])

    cut = ""
    bullet = _BULLET.search(text, place.end, end)
    if end - start > MAX_CHARS and bullet:
        end, cut = bullet.start(), " …"
    if end - start > MAX_CHARS or (start == 0 and not text[0].isupper()):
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
    # The vet must see which drug a dose is for: the section names it, or the verifier checked its name.
    if _holds_a_dose(key) and claim.dose is None and not prepared.section_key.strip():
        return Excerpt(reason=RejectReason.DRUG_NOT_IN_SOURCE)
    if named and asked is not None and asked.value not in named:
        return Excerpt(reason=RejectReason.SPECIES_MISMATCH)
    return Excerpt(text=shown)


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
    r"|(?:milli|micro)?grams?|millilit(?:er|re)s?|units?)\b"
)


def _holds_a_dose(key: str) -> bool:
    return any(q.dose_like for q in extract(key).quantities) or _COUNTED.search(key) is not None


# ---------------------------------------------------------------- what must be quoted

# Anything about a dose, a warning or what to do. Deliberately wide: the cost of a wrong match is a
# quotation where a rewording would have done.
_RISK = re.compile(
    r"[^\x00-\x7f]|\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|half|double|twice|once|daily"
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
    """True if neither text has a word the other lacks, apart from linking words."""
    return _words(a) == _words(b)


def _words(text: str) -> set[str]:
    found = re.findall(r"[^\W_]+", match_key(normalise(text).text))
    return {stem(w) for w in found if w not in _LINKING}
