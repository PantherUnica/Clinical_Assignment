"""From words to codes (P2-T05.3). Exact names and synonyms only: an unknown word stays unmapped."""

from __future__ import annotations

from dataclasses import dataclass

import psycopg


@dataclass(frozen=True)
class Code:
    source_id: str
    code: str
    name: str
    kind: str | None


def find_codes(conn: psycopg.Connection, text: str) -> list[Code]:
    """Every code with exactly this name. More than one from a set means the words are ambiguous: the caller
    is told, and nothing is chosen here. An empty list means unmapped."""
    key = " ".join(text.replace(chr(0), " ").split()).lower()
    rows = conn.execute(
        "SELECT DISTINCT c.source_id, c.code, c.name, c.kind FROM ontology_term t"
        " JOIN ontology_concept c USING (source_id, code) WHERE t.term_key = %s ORDER BY 1, 2",
        (key,),
    ).fetchall()
    return [Code(*row) for row in rows]
