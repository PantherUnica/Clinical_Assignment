"""The re-check of written text (FR-014, SAF-001, SAF-005; P1-T06).

A writer gets verified claims and returns text. Each sentence must end with its markers, such as [1] or
[1][2]. A sentence about a dose, a species or a warning is never kept: the book's own words are shown
instead (decision P1-D8). Any other sentence is kept only if it uses the same words as the book sentence
it cites and the verifier accepts it. A sentence that fails is removed, never repaired.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from vetai.contracts import Claim
from vetai.contracts.response import CITATION_MARKER
from vetai.contracts.verification import Passage, RejectReason, VerificationResult
from vetai.verify.excerpt import must_be_quoted, same_words

Verify = Callable[[Sequence[Claim], Sequence[Passage]], VerificationResult]

# A sentence ends at . ! or ? (and its markers) before a capital letter, but not at "p.o.".
_SENTENCE_END = re.compile(r"(?<![A-Za-z]\.[A-Za-z])[.!?](?:\s*\[\d{1,3}\])*(?=\s+[A-Z])")
_MARKS = re.compile(r"\[\d{1,3}\](?:\s*\[\d{1,3}\])*\s*[.!?]?$")
MAX_TEXT = 20_000
MAX_SENTENCE = 2_000  # Claim.text limit


@dataclass(frozen=True)
class Removed:
    sentence: int  # position in the written text, from 0
    reasons: tuple[RejectReason, ...]


@dataclass(frozen=True)
class Written:
    """Sentences that may be shown. Marker [n] points at `cited[n - 1]`, a position in the sources."""

    text: str
    cited: tuple[int, ...]
    removed: tuple[Removed, ...] = ()


def recheck(text: str, sources: Sequence[str], verify: Verify) -> Written:
    """Keep the sentences their sources support. Marker [n] is sources[n - 1], a sentence of the book."""
    if len(text) > MAX_TEXT:
        return Written("", (), (Removed(0, (RejectReason.ADDED_CONTENT,)),))
    lines = [_sentences(" ".join(line.split())) for line in text.splitlines()]
    sentences = [s for line in lines for s in line]
    reasons: list[set[RejectReason]] = []
    checks: list[tuple[int, Claim]] = []
    used: set[int] = set()
    for i, sentence in enumerate(sentences):
        marks = _MARKS.search(sentence) if len(sentence) <= MAX_SENTENCE else None
        body = sentence[: marks.start()].strip().lstrip("-*• ") if marks else ""
        numbers = {int(n) for n in CITATION_MARKER.findall(sentence)}
        failed: set[RejectReason] = set()
        if len(sentence) > MAX_SENTENCE:
            failed.add(RejectReason.ADDED_CONTENT)
        elif not body or CITATION_MARKER.search(body):
            failed.add(RejectReason.UNCITED)
        elif not all(1 <= n <= len(sources) for n in numbers):
            failed.add(RejectReason.UNKNOWN_CITATION)
        else:
            cited_text = [sources[n - 1] for n in sorted(numbers)]
            if any(must_be_quoted(t) for t in (body, *cited_text)) or not all(
                same_words(body, t) for t in cited_text
            ):
                failed.add(RejectReason.MUST_BE_QUOTED)
            else:
                used |= numbers
                checks += [
                    (i, Claim(claim_id=f"s{i}.{n}", text=body, quote=sources[n - 1], source_ids=[f"s{n}"]))
                    for n in sorted(numbers)
                ]
        reasons.append(failed)

    if checks:
        passages = [Passage(source_id=f"s{n}", text=sources[n - 1]) for n in sorted(used)]
        result = verify([claim for _, claim in checks], passages)
        for (i, _), verdict in zip(checks, result.verdicts, strict=True):
            reasons[i] |= set(verdict.reasons)

    cited: list[int] = []

    def renumber(match: re.Match[str]) -> str:
        position = int(match.group(1)) - 1
        if position not in cited:
            cited.append(position)
        return f"[{cited.index(position) + 1}]"

    kept_lines: list[str] = []
    i = 0
    for line in lines:
        kept = []
        for sentence in line:
            if not reasons[i]:
                kept.append(CITATION_MARKER.sub(renumber, sentence))
            i += 1
        if kept:
            kept_lines.append(" ".join(kept))
    removed = tuple(Removed(i, tuple(sorted(found))) for i, found in enumerate(reasons) if found)
    return Written("\n".join(kept_lines), tuple(cited), removed)


def _sentences(line: str) -> list[str]:
    out: list[str] = []
    start = 0
    for m in _SENTENCE_END.finditer(line):
        out.append(line[start : m.end()].strip())
        start = m.end()
    out.append(line[start:].strip())
    return [s for s in out if s]
