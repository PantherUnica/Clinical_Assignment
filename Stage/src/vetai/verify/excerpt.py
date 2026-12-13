"""The book's own words for a claim (decision P1-D8).

A verified claim only points at a passage, and what the vet reads is that passage, whole. Nothing is cut
out of it: a cut can lose the heading, warning, drug or species that the rest depends on, and no list of
rules found them all (three independent reviews). A passage that could mislead by itself is not shown.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from vetai.contracts import Claim, Species
from vetai.contracts.verification import RejectReason
from vetai.text import match_key, normalise
from vetai.text.clinical import cue_words, extract, limits, species_mentions, unreadable_number
from vetai.verify.prepare import PreparedPassage, find_quote

MAX_CHARS = 3_500  # about a page

# A first sentence that leans on one before the passage.
LEANS = re.compile(
    r"(?:It|This|That|These|Those|They|Such|However|Therefore|Thus|Also|But|And|Or|Instead|Otherwise"
    r"|Alternatively|Similarly|Then|Hence|Likewise|The above|Its|In addition"
    r"|In these|In this|In such|If so|If not|If this|Except|Unless|Only)\b"
)
_FINISHED = re.compile(r"[.!?][)\]\"'\N{RIGHT DOUBLE QUOTATION MARK}]*\s*$")
_BRACKETED = re.compile(r"\[[^\]a-z]*\d[^\]a-z]*\]", re.IGNORECASE)  # "[2]", "[1, 3]"

_NUMBER = r"(?:\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|half|quarter|twice|once|double)\b)"
_ANY_NUMBER = re.compile(_NUMBER)
# An amount in words the quantity reader does not know. Deliberately wide.
_AMOUNT = re.compile(
    r"\b(?:tab(?:let)?s?|cap(?:sule)?s?|drops?|puffs?|sprays?|pipettes?|spot-?ons?|patch(?:es)?|chews?"
    r"|sachets?|scoops?|(?:tea|table)spoons?(?:ful)?|collars?|vials?|ampou?les?|syringes?|pumps?|cc|kilos?"
    r"|(?:milli|micro|kilo)?grams?|millilit(?:er|re)s?|units?|per kg)\b|/\s?kg\b"
    r"|\d\s?-?\s?(?:mg|mcg|g|ml|iu)\b|\d\s?%|\d\s?:\s?\d"
    rf"|\b(?:give|apply|administer|inject|infuse|take)\b[^.]*{_NUMBER}"
)


@dataclass(frozen=True)
class Excerpt:
    """Text to show, or the reason nothing may be shown."""

    text: str = ""
    reason: RejectReason | None = None


def book_words(prepared: PreparedPassage, claim: Claim, asked: Species | None = None) -> Excerpt:
    """The whole passage the claim's quote is in, for a question about the species asked."""
    if find_quote(prepared, claim.quote) is None:
        return Excerpt(reason=RejectReason.QUOTE_NOT_FOUND)
    if prepared.has_instructions:
        return Excerpt(reason=RejectReason.INSTRUCTION_IN_SOURCE)
    shown = " ".join(prepared.passage.text.split())
    starts_whole = shown[0].isupper() and not LEANS.match(shown)
    if len(shown) > MAX_CHARS or len(shown.split()) < 4 or not starts_whole or not _FINISHED.search(shown):
        return Excerpt(reason=RejectReason.NO_CLEAR_CONTEXT)
    if _BRACKETED.search(shown):
        return Excerpt(reason=RejectReason.UNCITED)  # it would read as one of the answer's own markers
    if unreadable_number(prepared.key) or unreadable_number(prepared.passage.text.lower()):
        return Excerpt(reason=RejectReason.UNREADABLE_NUMBER)
    # No dose without a confirmed species. Any number may be a dose.
    named = {m.species for m in species_mentions(prepared.key)}
    if (_ANY_NUMBER.search(prepared.key) or holds_a_dose(prepared.key)) and (asked is None or not named):
        return Excerpt(reason=RejectReason.SPECIES_NOT_BOUND)
    if asked is not None and named and asked.value not in named:
        return Excerpt(reason=RejectReason.SPECIES_MISMATCH)
    if asked is not None:  # 2.4.0 (P3-D12): the passage is about the asked animal, by heading or text
        about = named | {m.species for m in species_mentions(prepared.section_key)}
        if not about:
            return Excerpt(reason=RejectReason.SPECIES_NOT_IN_SOURCE)
        claimed = {m.species for m in species_mentions(match_key(normalise(claim.text).text))}
        if asked.value not in about or (claimed and asked.value not in claimed):
            return Excerpt(reason=RejectReason.SPECIES_MISMATCH)
    # The drug a dose is for must be in the claim's fields, where the verifier checks it.
    if claim.dose is None and holds_a_dose(f"{claim.text} {claim.quote}"):
        return Excerpt(reason=RejectReason.DRUG_NOT_IN_SOURCE)
    return Excerpt(text=shown)


def holds_a_dose(text: str) -> bool:
    """True if the text gives an amount of a drug, in any wording the code knows."""
    key = match_key(normalise(text).text)
    return any(q.dose_like for q in extract(key).quantities) or _AMOUNT.search(key) is not None


# ---------------------------------------------------------------- what a writer may not say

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


def same_words(a: str, b: str) -> bool:
    """True if both texts have the same words in the same order."""
    return _words(a) == _words(b)


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", match_key(normalise(text).text))
