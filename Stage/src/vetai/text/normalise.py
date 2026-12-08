"""Text cleanup that keeps a map back to the original characters (P1-T04.1).

Rules, in order:
  1. Unicode NFKC, one character at a time (ligatures such as "fi" become two letters; the micro sign
     becomes Greek mu; a non-breaking space becomes a space).
  2. Soft hyphens and zero-width characters are removed. Every dash and minus becomes "-". Curly
     quotes become straight ones. Tabs become spaces; Windows line ends become "\\n".
  3. A word broken by a hyphen at a line end is joined ("fail-\\nure" becomes "failure"). Between two
     digits only the line break is removed, so "10-\\n20" stays the range "10-20".
  4. Runs of spaces become one space, spaces next to a line break are dropped, and blank lines collapse.

Digits and decimal points are never changed, added or removed.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

_DROP = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
_DASHES = frozenset("\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d")
_SINGLE_QUOTES = frozenset("\u2018\u2019\u201a\u201b\u2032")
_DOUBLE_QUOTES = frozenset("\u201c\u201d\u201e\u201f\u2033")


@dataclass(frozen=True)
class NormalisedText:
    """Normalised text, and for each of its characters the index of the original character it came from."""

    text: str
    origin: tuple[int, ...]

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        """The original [start, end) that the normalised [start, end) came from."""
        if not 0 <= start < end <= len(self.text):
            raise ValueError(f"span {start}:{end} is outside the text (length {len(self.text)})")
        return self.origin[start], self.origin[end - 1] + 1


def _simple_map(ch: str) -> str:
    if ch in _DROP:
        return ""
    if ch in _DASHES:
        return "-"
    if ch in _SINGLE_QUOTES:
        return "'"
    if ch in _DOUBLE_QUOTES:
        return '"'
    if ch == "\t":
        return " "
    return ch


def _map_char(ch: str) -> str:
    return "".join(_simple_map(c) for c in unicodedata.normalize("NFKC", _simple_map(ch)))


def _join_line_break_hyphens(chars: list[tuple[str, int]]) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    i = 0
    n = len(chars)
    while i < n:
        ch = chars[i][0]
        if ch == "-" and out and i + 1 < n:
            j = i + 1
            while j < n and chars[j][0] == " ":
                j += 1
            if j < n and chars[j][0] == "\n":
                k = j + 1
                while k < n and chars[k][0] == " ":
                    k += 1
                prev = out[-1][0]
                nxt = chars[k][0] if k < n else ""
                if prev.isalpha() and nxt.isalpha() and nxt.islower():
                    i = k  # drop the hyphen and the break: one word again
                    continue
                if prev.isdigit() and nxt.isdigit():
                    out.append(chars[i])
                    i = k  # keep the hyphen (a range), drop the break
                    continue
        out.append(chars[i])
        i += 1
    return out


def _collapse_whitespace(chars: list[tuple[str, int]]) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for item in chars:
        ch = item[0]
        if ch == " ":
            if not out or out[-1][0] in " \n":
                continue
            out.append(item)
        elif ch == "\n":
            while out and out[-1][0] == " ":
                out.pop()
            if not out or out[-1][0] == "\n":
                continue
            out.append(item)
        else:
            out.append(item)
    while out and out[-1][0] in " \n":
        out.pop()
    return out


def normalise(original: str) -> NormalisedText:
    # Walk the original so every output character keeps its index; "\r\n" and a lone "\r" become "\n".
    chars: list[tuple[str, int]] = []
    i = 0
    while i < len(original):
        ch = original[i]
        if ch == "\r":
            chars.append(("\n", i))
            i += 2 if original[i + 1 : i + 2] == "\n" else 1
            continue
        for out_ch in _map_char(ch):
            chars.append((out_ch, i))
        i += 1
    chars = _join_line_break_hyphens(chars)
    chars = _collapse_whitespace(chars)
    return NormalisedText("".join(c for c, _ in chars), tuple(o for _, o in chars))


def match_key(text: str) -> str:
    """Lower case, with line breaks as spaces, and exactly the same length as `text`.

    Used for matching only, so offsets found in the key are offsets in the normalised text.
    """
    out = []
    for ch in text:
        if ch == "\n":
            out.append(" ")
            continue
        low = ch.lower()
        out.append(low if len(low) == 1 else ch)
    return "".join(out)
