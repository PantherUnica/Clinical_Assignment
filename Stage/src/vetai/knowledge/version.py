"""One ID for everything the knowledge base holds, so an answer can be traced to it (P2-T08.1, NFR-009)."""

from __future__ import annotations

import psycopg

# Each part is every row it holds, in one fixed order. Vectors are named by their model and the text they
# were made from, not by their numbers, which may differ in the last digit on another machine.
_PARTS = {
    "corpus": "SELECT concat_ws('|', passage_id, coalesce(section, ''), coalesce(chapter, ''),"
    " coalesce(above, ''), body_sha256, page_start, page_end, reasons::text, searchable) AS x FROM passage",
    "embedding_model": "SELECT concat_ws('|', model, input_md5, part) AS x FROM passage_vector",
    "ontology": "SELECT concat_ws('|', source_id, code, name, kind) AS x FROM ontology_concept"
    " UNION ALL SELECT concat_ws('|', source_id, code, term) FROM ontology_term"
    " UNION ALL SELECT concat_ws('|', source_id, code, parent) FROM ontology_is_a",
    "graph": "SELECT concat_ws('|', passage_id, source_id, code) AS x FROM graph_mention",
    "pharmacology": "SELECT s::text AS x FROM served_dose s",
}


def knowledge_version(conn: psycopg.Connection) -> dict[str, str]:
    """A short hash for each part of the knowledge base; "none" for an empty one."""
    out = {}
    for part, rows in _PARTS.items():
        found = conn.execute(
            f"SELECT md5(string_agg(md5(x), '' ORDER BY x COLLATE \"C\")) FROM ({rows}) r"  # noqa: S608
        ).fetchone()
        out[part] = found[0][:12] if found and found[0] else "none"
    return out
