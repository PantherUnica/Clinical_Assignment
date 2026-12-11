"""Link every passage that may be shown to the medical codes it names (P2-T05.4). Prints counts only.

python scripts/build_graph.py
"""

from __future__ import annotations

from vetai.config import Database, DbRole, get_admin_settings
from vetai.db import connect
from vetai.graph import KINDS, Codes, mentions


def main() -> int:
    with connect(get_admin_settings(), Database.KNOWLEDGE, DbRole.MIGRATOR) as conn:
        known: dict[str, Codes] = {}
        for key, source_id, code in conn.execute(
            "SELECT t.term_key, t.source_id, t.code FROM ontology_term t JOIN ontology_concept c"
            " USING (source_id, code) WHERE c.kind = ANY(%s) AND length(t.term_key) > 2",
            (KINDS,),
        ):
            known[key] = (*known.get(key, ()), (source_id, code))
        rows = conn.execute(
            "SELECT passage_id, coalesce(section || '. ', '') || body FROM passage"
            " WHERE showable AND searchable"
        ).fetchall()
        links = 0
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("DELETE FROM graph_mention")
            with cur.copy("COPY graph_mention (passage_id, source_id, code) FROM STDIN") as copy:
                for passage_id, text in rows:
                    found = mentions(text, known)
                    for source_id, code in sorted({c for codes in found.values() for c in codes}):
                        copy.write_row((passage_id, source_id, code))
                        links += 1
    print(f"{len(known):,} names, {len(rows):,} passages, {links:,} links")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
