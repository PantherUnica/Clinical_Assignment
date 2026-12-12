"""The knowledge graph: medical codes, and the passages that name them (P2-T05.4, ADR-004).

The graph's ranking is joined with those of the ordinary search (P2-D5); when it finds nothing or fails, the
ordinary search stands alone. It only ever finds passages: what it knows is never shown to a vet.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Literal

import psycopg

from vetai.contracts import Species
from vetai.models.embedding import VERSION, Vectors, literal
from vetai.retrieval.fulltext import Found
from vetai.retrieval.hybrid import for_species, hybrid

__all__ = ["KINDS", "Retrieved", "find", "mentions", "phrases", "search_graph"]

# The kinds of code that a question can be about. Units, body parts and occupations are not.
KINDS = [
    *("disorder", "finding", "organism", "substance", "medicinal product", "procedure"),  # SNOMED CT
    *("Diagnosis", "Procedure", "Presenting complaint", "Diagnostic test"),  # VeNom
]
_LONGEST = 6  # words
_WORD = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*")

Codes = tuple[tuple[str, str], ...]  # (set, code)

_SEARCH = """
WITH asked AS (
    SELECT * FROM unnest(%(n)s::int[], %(sources)s::text[], %(codes)s::text[]) AS a (n, source_id, code)
),
near AS (
    SELECT n, source_id, code FROM asked
    UNION SELECT a.n, i.source_id, i.code
    FROM asked a JOIN ontology_is_a i ON i.source_id = a.source_id AND i.parent = a.code
),
hit AS (
    SELECT DISTINCT n.n, p.passage_id, p.input_md5
    FROM near n JOIN graph_mention m USING (source_id, code) JOIN passage p USING (passage_id)
    WHERE p.showable AND p.searchable
),
rare AS (
    SELECT n, ln(1 + (SELECT count(*) FROM passage WHERE showable) / count(*)::float) AS weight
    FROM hit GROUP BY n
),
scored AS (
    SELECT passage_id, input_md5, sum(weight) AS score FROM hit JOIN rare USING (n) GROUP BY 1, 2
),
placed AS (
    SELECT s.passage_id, s.score, (
        SELECT min(v.embedding <=> %(vector)s::vector) FROM passage_vector v
        WHERE v.input_md5 = s.input_md5 AND v.model = %(model)s
    ) AS distance
    FROM scored s
)
SELECT p.passage_id, p.source_id, p.section, p.body, p.page_start, p.page_end, p.showable,
       placed.score, concat_ws(' | ', p.chapter, p.above)
FROM placed JOIN passage p USING (passage_id)
ORDER BY placed.score DESC, placed.distance, p.passage_id
LIMIT 100
"""


@dataclass(frozen=True)
class Retrieved:
    passages: list[Found]
    by: Literal["graph", "passages"]
    why_not_graph: str | None = None


def phrases(text: str) -> Iterator[tuple[int, int, str]]:
    """Every run of up to six words: (first word, word after the last, the words)."""
    words = [m[0].lower() for m in _WORD.finditer(text)]
    for start in range(len(words)):
        for end in range(start + 1, min(start + _LONGEST, len(words)) + 1):
            yield start, end, " ".join(words[start:end])


def mentions(text: str, known: Mapping[str, Codes]) -> dict[str, Codes]:
    """The known names in a text. Where two overlap the longer is taken: not "fever" from "valley fever"."""
    found = [(start, end, phrase) for start, end, phrase in phrases(text) if phrase in known]
    taken: set[int] = set()
    out: dict[str, Codes] = {}
    for start, end, phrase in sorted(found, key=lambda f: (f[0] - f[1], f[0])):
        if taken.isdisjoint(range(start, end)):
            taken.update(range(start, end))
            out[phrase] = known[phrase]
    return out


def _known(conn: psycopg.Connection, question: str) -> dict[str, Codes]:
    rows = conn.execute(
        "SELECT t.term_key, t.source_id, t.code FROM ontology_term t JOIN ontology_concept c"
        " USING (source_id, code) WHERE t.term_key = ANY(%s) AND c.kind = ANY(%s)",
        ([p for _, _, p in phrases(question)], KINDS),
    ).fetchall()
    known: dict[str, set[tuple[str, str]]] = {}
    for key, source_id, code in rows:
        known.setdefault(key, set()).add((source_id, code))
    return {key: tuple(sorted(codes)) for key, codes in known.items()}


def search_graph(conn: psycopg.Connection, question: str, vector: Vectors) -> list[Found]:
    """Passages that name what the question names, rarer names first. Every one may be shown."""
    named = mentions(question, _known(conn, question))
    asked = [(n, *code) for n, codes in enumerate(named.values()) for code in codes]
    if not asked:
        return []
    rows = conn.execute(
        _SEARCH,
        {
            "n": [n for n, _, _ in asked],
            "sources": [s for _, s, _ in asked],
            "codes": [c for _, _, c in asked],
            "vector": literal(vector),
            "model": VERSION,
        },
    ).fetchall()
    return [Found(*row) for row in rows]


def find(
    conn: psycopg.Connection,
    question: str,
    vector: Vectors,
    *,
    species: Species | None = None,
    limit: int = 6,
    per_book: int = 1,  # one passage a book finds the books a question needs (P2-D7, dev questions)
) -> Retrieved:
    """The best passages by graph, words and meaning together; without the graph if it has none or fails."""
    question = question.replace(chr(0), " ")
    try:
        with conn.transaction():  # so that a failure here does not spoil the search below
            found = for_species(search_graph(conn, question, vector), species)
        why = None if found else "nothing found"
    except psycopg.Error as exc:
        found, why = [], f"failed: {type(exc).__name__}"
    passages = hybrid(conn, question, vector, species=species, graph=found, limit=limit, per_book=per_book)
    return Retrieved(passages, "graph" if found else "passages", why)
