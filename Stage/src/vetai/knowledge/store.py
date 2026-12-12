"""Writing books and their passages to the knowledge database (P2-T02.3)."""

from __future__ import annotations

from collections.abc import Iterable

import psycopg

from vetai.knowledge.corpus import BookFile
from vetai.knowledge.passages import Built

FORMULARIES = frozenset({"bsava-formulary", "plumbs-drug-handbook", "wsava-essential-medicines"})
NOT_SEARCHED = frozenset({"saunders-vet-dictionary"})  # P2-D2: it would crowd out the textbooks


def load_book(conn: psycopg.Connection, book: BookFile, passages: Iterable[Built]) -> int:
    """Replace everything stored for this book, in one transaction. Loading twice changes nothing."""
    rows = [
        (
            p.passage_id,
            book.book_id,
            p.section,
            p.above,
            p.text,
            p.sha256,
            p.page_start,
            p.page_end,
            p.ocr,
            list(p.reasons),
            book.book_id not in NOT_SEARCHED,
        )
        for p in passages
    ]
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM passage WHERE source_id = %s", (book.book_id,))
        cur.execute(
            "INSERT INTO knowledge_source (source_id, kind, title, edition, file_sha256, licence_status)"
            " VALUES (%s, %s, %s, %s, %s, 'not_cleared') ON CONFLICT (source_id) DO UPDATE SET"
            " kind = EXCLUDED.kind, title = EXCLUDED.title, edition = EXCLUDED.edition,"
            " file_sha256 = EXCLUDED.file_sha256",
            (
                book.book_id,
                "formulary" if book.book_id in FORMULARIES else "book",
                book.title,
                book.edition or None,
                book.sha256,
            ),
        )
        cur.executemany(
            "INSERT INTO passage (passage_id, source_id, section, above, body, body_sha256, page_start,"
            " page_end, scanned, reasons, searchable) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            rows,
        )
    return len(rows)
