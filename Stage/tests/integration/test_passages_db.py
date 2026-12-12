"""Passages in the real database: loading, searching, and what the service may not do (P2-T02.3, P2-T04.2)."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import numpy as np
import psycopg
import pytest

from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect, migrations
from vetai.evaluation.datasets import HeldOutError
from vetai.evaluation.questions import load_gate_questions, load_questions, required_book_recall
from vetai.knowledge.corpus import BookFile
from vetai.knowledge.passages import Built
from vetai.knowledge.store import load_book
from vetai.models.embedding import DIMENSIONS, VERSION, Vectors, literal
from vetai.retrieval import search
from vetai.retrieval.hybrid import hybrid, nearest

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


def towards(axis: int) -> Vectors:
    vector: Vectors = np.zeros(DIMENSIONS, dtype=np.float32)
    vector[axis] = 1
    return vector


def give_vector(conn: psycopg.Connection, passage_id: str, *vectors: Vectors) -> None:
    for part, vector in enumerate(vectors):
        conn.execute(
            "INSERT INTO passage_vector SELECT input_md5, %s, %s, %s FROM passage WHERE passage_id = %s",
            (VERSION, part, literal(vector), passage_id),
        )


def test_search_by_meaning_and_by_words_are_joined(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is sedative."), passage("a", 1, "Other words.")])
    load_book(conn, book("b"), [passage("b", 0, "Fictozolam calms."), passage("b", 1, "Unrelated.")])
    give_vector(conn, "a:000001", towards(1), towards(0))  # a long passage: its second part is the close one
    give_vector(conn, "b:000000", towards(0))
    give_vector(conn, "b:000001", towards(2))
    assert [f.passage_id for f in nearest(conn, towards(0), limit=2)] == ["a:000001", "b:000000"]
    assert hybrid(conn, "fictozolam", towards(0))[0].passage_id == "b:000000"  # best in both
    assert [f.source_id for f in hybrid(conn, "fictozolam", towards(0), per_book=1)] == ["b", "a"]


def test_loading_a_book_again_keeps_its_vectors(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is sedative.")])
    give_vector(conn, "a:000000", towards(0))
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is sedative.")])
    assert len(nearest(conn, towards(0))) == 1
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is not sedative.")])  # new text: no old vector
    assert nearest(conn, towards(0)) == []


@pytest.mark.safety
def test_search_by_meaning_does_not_find_what_may_not_be_shown(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Fictozolam is sedative.", None, "after_jump")])
    load_book(conn, book("saunders-vet-dictionary"), [passage("d", 0, "Fictozolam: a made-up drug.")])
    give_vector(conn, "a:000000", towards(0))
    give_vector(conn, "d:000000", towards(0))
    assert nearest(conn, towards(0)) == hybrid(conn, "fictozolam", towards(0)) == []


def test_the_test_questions_are_refused_outside_the_gate() -> None:
    for refused in (lambda: load_questions("test"), load_gate_questions):
        with pytest.raises(HeldOutError):
            refused()
    assert required_book_recall(["a", "b"], ["a", "c", "a"]) == 0.5


def test_a_chapter_about_the_question_raises_its_passages(conn: psycopg.Connection) -> None:
    load_book(conn, book("a"), [passage("a", 0, "Give it twice."), passage("a", 1, "Give it once.")])
    for passage_id in ("a:000000", "a:000001"):
        give_vector(conn, passage_id, towards(0))
    for passage_id, chapter, axis in (("a:000000", "Other things", 3), ("a:000001", "Fictitis", 0)):
        conn.execute("UPDATE passage SET chapter = %s WHERE passage_id = %s", (chapter, passage_id))
        conn.execute(
            "INSERT INTO passage_vector VALUES (md5(%s), %s, 0, %s)",
            (chapter, VERSION, literal(towards(axis))),
        )
    assert [f.passage_id for f in nearest(conn, towards(0))] == ["a:000001", "a:000000"]
