"""The graph joins the search; a wrong or missing link never hides a passage (P2-T05.4, P2-T04.4)."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from tests.integration.test_passages_db import book, give_vector, passage, towards
from vetai.config import AdminSettings, Database, DbRole
from vetai.contracts import Species
from vetai.db import connect, migrations
from vetai.graph import find, mentions
from vetai.knowledge.passages import Built
from vetai.knowledge.store import load_book
from vetai.knowledge.version import knowledge_version
from vetai.ontology.load import VENOM, CodeSet, load
from vetai.retrieval.hybrid import hybrid

pytestmark = pytest.mark.integration


@pytest.fixture
def conn(settings: AdminSettings, scratch_db: Callable[[], str]) -> Iterator[psycopg.Connection]:
    name = scratch_db()
    migrations.upgrade(settings, Database.KNOWLEDGE, dbname=name)
    with connect(settings, name, DbRole.MIGRATOR) as conn:
        load_book(
            conn, book("a"), [passage("a", 0, "Fictitis in dogs is mild."), passage("a", 1, "Placebrine.")]
        )
        load_book(conn, book("b"), [passage("b", 0, "Fictitis in cats is severe.")])
        for passage_id in ("a:000000", "b:000000"):
            give_vector(conn, passage_id, towards(0))
        load(
            conn,
            VENOM,
            CodeSet(
                names={"1": "Fictitis", "2": "Acute fictitis", "3": "Unused"},
                kinds={"1": "Diagnosis", "2": "Diagnosis", "3": "Diagnosis"},
                terms={("1", "Fictitis"), ("2", "Acute fictitis"), ("3", "Unused")},
                parents={("2", "1")},
            ),
        )
        yield conn


def link(conn: psycopg.Connection, passage_id: str | None, code: str) -> None:
    conn.execute("INSERT INTO graph_mention VALUES (%s, 'venom', %s)", (passage_id, code))


def test_the_graph_raises_a_passage_and_follows_links_between_codes(conn: psycopg.Connection) -> None:
    link(conn, "a:000000", "2")  # names the narrower disease; the question names the wider one
    result = find(conn, "What is fictitis?", towards(0))
    assert result.by == "graph" and result.passages[0].passage_id == "a:000000"


@pytest.mark.safety
def test_a_heading_above_about_another_species_rules_a_passage_out(conn: psycopg.Connection) -> None:
    load_book(conn, book("c"), [Built("c:000000", "Treatment", "Treat fictitis.", 1, 1, False, (), "Feline")])
    found = find(conn, "What is fictitis?", towards(0), species=Species.DOG)
    assert {p.source_id for p in found.passages} == {"a"}


@pytest.mark.safety
def test_a_wrong_link_does_not_hide_the_right_passage(conn: psycopg.Connection) -> None:
    load_book(conn, book("c"), [passage("c", 0, "Placebrine is blue.")])
    link(conn, "c:000000", "1")
    found = {p.passage_id for p in find(conn, "What is fictitis?", towards(0)).passages}
    assert found == {"a:000000", "b:000000", "c:000000"}


@pytest.mark.safety
def test_an_empty_graph_falls_back_and_says_so(conn: psycopg.Connection) -> None:
    for question in ("What is fictitis?", "Tell me about unused", "What is placebrine?"):
        result = find(conn, question, towards(0))
        assert result.by == "passages" and result.why_not_graph == "nothing found"
    assert find(conn, "What is fictitis?", towards(0)).passages == hybrid(
        conn, "What is fictitis?", towards(0), per_book=1
    )


@pytest.mark.safety
def test_a_failing_graph_falls_back_and_says_so(conn: psycopg.Connection) -> None:
    conn.execute("DROP TABLE graph_mention")
    result = find(conn, "What is fictitis?", towards(0))
    assert result.by == "passages" and result.passages and (result.why_not_graph or "").startswith("failed")


@pytest.mark.safety
def test_a_link_without_a_passage_is_refused(conn: psycopg.Connection) -> None:
    for passage_id, code in ((None, "1"), ("made-up", "1"), ("a:000000", "made-up")):
        with pytest.raises(psycopg.errors.IntegrityError), conn.transaction():
            link(conn, passage_id, code)


@pytest.mark.safety
def test_a_link_to_a_passage_that_may_not_be_shown_is_not_followed(conn: psycopg.Connection) -> None:
    load_book(conn, book("c"), [passage("c", 0, "Fictitis is secret.", None, "after_jump")])
    link(conn, "c:000000", "1")
    result = find(conn, "What is fictitis?", towards(0))
    assert "c" not in {p.source_id for p in result.passages}


@pytest.mark.safety
def test_a_passage_for_another_species_is_not_returned(conn: psycopg.Connection) -> None:
    load_book(
        conn,
        book("c"),
        [passage("c", 0, "Fictitis is common."), passage("c", 1, "Give twice for fictitis.", "Cats")],
    )
    for linked in (False, True):
        if linked:
            for passage_id in ("a:000000", "b:000000", "c:000000", "c:000001"):
                link(conn, passage_id, "1")
        result = find(conn, "What is fictitis?", towards(0), species=Species.DOG)
        assert result.by == ("graph" if linked else "passages")
        assert {p.passage_id for p in result.passages} == {"a:000000", "c:000000"}  # c says no species


@pytest.mark.safety
def test_books_that_disagree_are_both_returned(conn: psycopg.Connection) -> None:
    load_book(conn, book("c"), [passage("c", 0, "Fictitis in dogs is not mild.")])
    link(conn, "a:000000", "1")
    link(conn, "c:000000", "1")
    result = find(conn, "What is fictitis?", towards(0), species=Species.DOG)
    assert {p.source_id for p in result.passages} == {"a", "c"}


def test_longer_names_win() -> None:
    known = {"fever": (("s", "1"),), "valley fever": (("s", "2"),)}
    assert list(mentions("Valley fever, a disease.", known)) == ["valley fever"]
    assert list(mentions("Fever in the valley.", known)) == ["fever"]
    assert mentions("feverish", known) == {}


def test_the_version_follows_the_content(conn: psycopg.Connection) -> None:
    first = knowledge_version(conn)
    assert first["graph"] == first["pharmacology"] == "none" != first["corpus"]
    load_book(conn, book("b"), [passage("b", 0, "Fictitis in cats is severe.")])
    assert knowledge_version(conn) == first
    load_book(conn, book("b"), [passage("b", 0, "Fictitis in cats is mild.")])
    changed = knowledge_version(conn)
    assert changed["corpus"] != first["corpus"] and changed["ontology"] == first["ontology"]
    load_book(conn, book("b"), [passage("b", 0, "Fictitis in cats is severe.")])
    assert knowledge_version(conn) == first


@pytest.mark.safety
@pytest.mark.parametrize("chapter", ["Feline fictitis", "Fictitis in queens", "Mares and foals"])
def test_a_chapter_about_another_species_rules_its_passages_out(
    conn: psycopg.Connection, chapter: str
) -> None:
    load_book(conn, book("c"), [passage("c", 0, "Fictitis is treated at home.")])
    conn.execute("UPDATE passage SET chapter = %s WHERE source_id = 'c'", (chapter,))
    found = find(conn, "What is fictitis?", towards(0), species=Species.DOG)
    assert {p.source_id for p in found.passages} == {"a"}


@pytest.mark.safety
def test_a_chapter_does_not_keep_a_passage_its_own_text_rules_out(conn: psycopg.Connection) -> None:
    load_book(conn, book("c"), [passage("c", 0, "Fictitis in cats is treated at home.")])
    conn.execute("UPDATE passage SET chapter = 'Fictitis in dogs' WHERE source_id = 'c'")
    found = find(conn, "What is fictitis?", towards(0), species=Species.DOG)
    assert {p.source_id for p in found.passages} == {"a"}
