"""No dose without a confirmed species, and none that vets have not reviewed (FR-010, ground rules 1.3)."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from vetai.config import AdminSettings, Database, DbRole
from vetai.contracts.common import Species
from vetai.db import connect, migrations
from vetai.pharmacology import lookup

pytestmark = [pytest.mark.safety, pytest.mark.integration]


@pytest.fixture
def conn(settings: AdminSettings, scratch_db: Callable[[], str]) -> Iterator[psycopg.Connection]:
    name = scratch_db()
    migrations.upgrade(settings, Database.KNOWLEDGE, dbname=name)
    with connect(settings, name, DbRole.MIGRATOR) as conn:
        conn.execute(
            "INSERT INTO knowledge_source (source_id, kind, title) VALUES"
            " ('formulary', 'formulary', 'Made-up formulary'), ('book', 'book', 'Made-up book')"
        )
        yield conn


def add(
    conn: psycopg.Connection, species: str = "dog", source: str = "formulary", drug: str = "fictozolam"
) -> int:
    row = conn.execute(
        "INSERT INTO drug_dose (drug, species, amount_min, unit, route, source_id, page, quote) VALUES"
        " (%s, %s, 1.5, 'mg/kg', 'PO', %s, 7, 'Fictozolam: 1.5 mg/kg by mouth.') RETURNING dose_id",
        (drug, species, source),
    ).fetchone()
    assert row is not None
    return int(row[0])


def review(conn: psycopg.Connection, dose_id: int, *reviewers: str, approved: bool = True) -> None:
    for reviewer in reviewers:
        conn.execute(
            "INSERT INTO drug_dose_review (dose_id, content_md5, reviewer, credential, approved)"
            " SELECT dose_id, content_md5, %s, 'DVM', %s FROM drug_dose WHERE dose_id = %s",
            (reviewer, approved, dose_id),
        )


def test_a_dose_two_vets_approved_is_served_with_its_source(conn: psycopg.Connection) -> None:
    review(conn, add(conn), "Vet One", "Vet Two")
    found = lookup(conn, " Fictozolam ", Species.DOG)
    assert found.status == "found" and len(found.doses) == 1
    served = found.doses[0]
    assert str(served.dose.amount_min) == "1.5" and served.dose.species is Species.DOG
    assert (served.source_id, served.page) == ("formulary", 7)


@pytest.mark.parametrize("reviewers", [(), ("Vet One",), ("Vet One", " vet one ")])
def test_a_dose_without_two_different_reviewers_is_not_served(
    conn: psycopg.Connection, reviewers: tuple[str, ...]
) -> None:
    review(conn, add(conn), *reviewers)
    assert lookup(conn, "fictozolam", Species.DOG).status == "no_data"


def test_one_rejection_stops_a_dose(conn: psycopg.Connection) -> None:
    dose = add(conn)
    review(conn, dose, "Vet One", "Vet Two")
    review(conn, dose, "Vet Three", approved=False)
    assert lookup(conn, "fictozolam", Species.DOG).status == "no_data"


@pytest.mark.parametrize(
    "change",
    [
        "amount_min = 15",
        "species = 'cat'",
        "unit = 'mcg/kg'",
        "quote = 'Other.'",
        "page = 8",
        "frequency = 'daily'",
        "indication = 'fits'",
    ],
)
def test_a_changed_dose_needs_a_new_review(conn: psycopg.Connection, change: str) -> None:
    review(conn, add(conn), "Vet One", "Vet Two")
    conn.execute(f"UPDATE drug_dose SET {change}")  # noqa: S608  fixed strings
    assert all(lookup(conn, "fictozolam", s).status == "no_data" for s in Species)


def test_a_dog_dose_never_answers_for_a_cat(conn: psycopg.Connection) -> None:
    review(conn, add(conn, "dog"), "Vet One", "Vet Two")
    assert lookup(conn, "fictozolam", Species.CAT).status == "no_data"


def test_a_similar_name_is_not_an_answer(conn: psycopg.Connection) -> None:
    review(conn, add(conn), "Vet One", "Vet Two")
    for other in ("fictozola", "fictozolam hydrochloride", "%", "", "fictozolam_"):
        assert lookup(conn, other, Species.DOG).status == "no_data"


@pytest.mark.parametrize("species", [None, "", "horse", "unknown"])
def test_no_species_is_an_error(conn: psycopg.Connection, species: object) -> None:
    with pytest.raises(ValueError):
        lookup(conn, "fictozolam", species)  # type: ignore[arg-type]


def test_a_dose_from_a_book_that_is_not_a_formulary_is_not_served(conn: psycopg.Connection) -> None:
    review(conn, add(conn, source="book"), "Vet One", "Vet Two")  # P2-D2: Muller and Kirk was scanned
    assert lookup(conn, "fictozolam", Species.DOG).status == "no_data"


def test_the_database_refuses_bad_rows_and_reviews(conn: psycopg.Connection) -> None:
    dose = add(conn)
    for bad in (
        "INSERT INTO drug_dose_review VALUES (%s, repeat('0', 32), '  ', 'DVM', true)",
        "INSERT INTO drug_dose_review VALUES (%s, repeat('0', 32), NULL, 'DVM', true)",
        "INSERT INTO drug_dose_review VALUES (%s, repeat('0', 32), 'Vet One', '', true)",
        "UPDATE drug_dose SET amount_min = 0 WHERE dose_id = %s",
        "UPDATE drug_dose SET amount_min = 'NaN' WHERE dose_id = %s",
        "UPDATE drug_dose SET amount_max = 1 WHERE dose_id = %s",
        "UPDATE drug_dose SET species = 'horse' WHERE dose_id = %s",
        "UPDATE drug_dose SET species = NULL WHERE dose_id = %s",
        "UPDATE drug_dose SET quote = ' ' WHERE dose_id = %s",
        "UPDATE drug_dose SET drug = 'Fictozolam' WHERE dose_id = %s",
    ):
        with pytest.raises(psycopg.errors.IntegrityError), conn.transaction():
            conn.execute(bad, (dose,))


def test_the_service_sees_only_reviewed_doses(conn: psycopg.Connection, settings: AdminSettings) -> None:
    add(conn)
    conn.commit()
    with connect(settings, conn.info.dbname, DbRole.SUPERUSER, autocommit=True) as app:
        app.execute(f"SET ROLE {DbRole.APP.value}")
        assert app.execute("SELECT count(*) FROM served_dose").fetchone() == (0,)
        for statement in (
            "SELECT 1 FROM drug_dose",
            "SELECT 1 FROM drug_dose_review",
            "INSERT INTO drug_dose_review VALUES (1, repeat('0', 32), 'Me', 'DVM', true)",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                app.execute(statement)


@pytest.mark.safety
@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM drug_dose_review",
        "UPDATE drug_dose_review SET approved = true",
        "TRUNCATE drug_dose_review",
    ],
)
def test_a_review_cannot_be_changed_or_removed(conn: psycopg.Connection, statement: str) -> None:
    """Otherwise a rejected dose could be served again (safety review, Phase 2)."""
    dose = add(conn)
    review(conn, dose, "Vet One", "Vet Two")
    review(conn, dose, "Vet Three", approved=False)
    with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
        conn.execute(statement)
    assert lookup(conn, "fictozolam", Species.DOG).status == "no_data"
