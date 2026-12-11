"""Passages in the real database: loading, searching, and what the service may not do (P2-T02.3, P2-T04.2)."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect, migrations
from vetai.evaluation.datasets import HeldOutError
from vetai.evaluation.questions import load_questions, required_book_recall
from vetai.knowledge.corpus import BookFile
from vetai.knowledge.passages import Built
from vetai.knowledge.store import load_book
from vetai.retrieval import search

pytestmark = pytest.mark.integration


def book(book_id: str) -> BookFile:
    return BookFile(book_id, book_id, "1st", f"{book_id}.pdf", "0" * 64, 1, False)


def passage(book_id: str, n: int, text: str, section: str | None = None, *reasons: str) -> Built:
    return Built(f"{book_id}:{n:06d}", section, text, n + 1, n + 1, False, reasons)


@pytest.fixture
def conn(settings: AdminSettings, scratch_db: Callable[[], str]) -> Iterator[psycopg.Connection]:
    name = scratch_db()
    migrations.upgrade(settings, Database.KNOWLEDGE, dbname=name)
    with connect(settings, name, DbRole.MIGRATOR) as conn:
        yield conn


def everything(conn: psycopg.Connection) -> list[tuple[object, ...]]:
    return conn.execute("SELECT * FROM passage ORDER BY passage_id").fetchall()


def test_loading_twice_changes_nothing_and_a_rebuilt_book_replaces_the_old_one(
    conn: psycopg.Connection,
) -> None:
    made = [passage("a", n, f"Fictozolam number {n}.") for n in range(3)]
    load_book(conn, book("a"), made)
    load_book(conn, book("b"), [passage("b", 0, "Placebrine is green.")])
    before = everything(conn)
    load_book(conn, book("a"), made)
    assert everything(conn) == before and len(before) == 4
    load_book(conn, book("a"), made[:1])
    assert len(everything(conn)) == 2


def test_a_bad_row_loads_nothing(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is yellow.")])
    before = everything(conn)
    with pytest.raises(psycopg.errors.CheckViolation):
        load_book(conn, book("a"), [passage("a", 0, "New text here."), passage("a", 1, "")])
    assert everything(conn) == before


@pytest.mark.safety
def test_the_service_can_read_passages_but_not_change_them(settings: AdminSettings) -> None:
    with connect(settings, Database.KNOWLEDGE, DbRole.APP, autocommit=True) as app:
        app.execute("SELECT 1 FROM passage LIMIT 1")
        for statement in ("DELETE FROM passage", "UPDATE passage SET reasons = '{}'", "TRUNCATE passage"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                app.execute(statement)


@pytest.mark.safety
def test_a_passage_that_may_not_be_shown_is_not_found(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is sedative.", None, "after_jump")])
    assert search(conn, "fictozolam") == []
    assert len(search(conn, "fictozolam", showable_only=False)) == 1


def test_rare_words_count_more_and_the_order_is_fixed(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", n, "The dog is a common dog.") for n in range(20)])
    load_book(conn, book("b"), [passage("b", 0, "Fomepizole is an antidote.")])
    found = search(conn, "Which dog needs fomepizole?")
    assert found[0].source_id == "b"
    assert [f.passage_id for f in found] == ["b:000000", "a:000000", "a:000001"]  # at most two from a book
    assert found == search(conn, "Which dog needs fomepizole?")


def test_headings_are_searched_and_odd_questions_are_safe(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Dogs: 1 mg/kg by mouth.", "Co-amoxiclav")])
    assert search(conn, "co-amoxiclav dose")[0].section == "Co-amoxiclav"
    for odd in ("", "the of and", "' | & ! : * <-> \\ \"", "x\x00y", "'; DROP TABLE passage; --"):
        assert search(conn, odd) == []


def test_the_dictionary_is_kept_out_of_results(conn: psycopg.Connection) -> None:
    load_book(conn, book("saunders-vet-dictionary"), [passage("d", 0, "Fictozolam: a made-up drug.")])
    assert search(conn, "fictozolam") == []


def test_the_test_questions_are_refused_outside_the_gate() -> None:
    with pytest.raises(HeldOutError):
        load_questions("test")
    assert required_book_recall(["a", "b"], ["a", "c", "a"]) == 0.5
