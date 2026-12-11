"""Loading medical codes and finding them by name (P2-T05.2, P2-T05.3), on a small made-up dump."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import psycopg
import pytest

from vetai.config import AdminSettings, Database, DbRole
from vetai.db import connect, migrations
from vetai.ontology.load import SNOMED, VENOM, CodeSet, load, read_loinc, read_snomed, read_venom
from vetai.ontology.lookup import find_codes

pytestmark = pytest.mark.integration


def table(name: str, columns: str, *rows: str) -> list[bytes]:
    text = [f"COPY {name} ({columns}) FROM stdin;", *(r.replace("|", "\t") for r in rows), chr(92) + "."]
    return [(line + "\n").encode() for line in text]


FULL, SHORT, IS_A = "900000000000003001", "900000000000013009", "116680003"
SNOMED_DUMP = [
    *table(
        "snomed.sct2_concept", "id, active", "1|t", "2|t", "3|f", "4|t", "5|t"
    ),  # 3 is retired, 4 has no name
    *table(
        "snomed.sct2_description",
        "active, concept_id, type_id, term",
        f"t|1|{FULL}|Fictitis (disorder)",
        f"t|1|{SHORT}|Fictitis",
        f"t|2|{FULL}|Acute fictitis (disorder)",
        f"t|2|{SHORT}|Cold",
        f"f|2|{SHORT}|Retired name",
        f"t|5|{SHORT}|Short name only",
        f"t|3|{FULL}|Retired thing (disorder)",
    ),
    *table(
        "snomed.sct2_relationship",
        "active, source_id, destination_id, type_id",
        f"t|2|1|{IS_A}",
        f"f|1|2|{IS_A}",
        "t|1|2|363698007",
        f"t|2|3|{IS_A}",
    ),
]
VENOM_DUMP = [
    *table("staging.venom_subset", "data_dictionary_id, subset", "10|Diagnosis"),
    *table("staging.venom_terms", "data_dictionary_id, term_name, active", "10|Fictitis|t", "11|Old|f"),
    *table("staging.venom_synonyms", "data_dictionary_id, term_label", "10|Cold", "11|Older"),
]


@pytest.fixture
def conn(settings: AdminSettings, scratch_db: Callable[[], str]) -> Iterator[psycopg.Connection]:
    name = scratch_db()
    migrations.upgrade(settings, Database.KNOWLEDGE, dbname=name)
    with connect(settings, name, DbRole.MIGRATOR) as conn:
        yield conn


def test_only_active_named_codes_are_loaded_and_loading_twice_changes_nothing(
    conn: psycopg.Connection,
) -> None:
    for _ in range(2):
        assert load(conn, SNOMED, read_snomed(SNOMED_DUMP)) == (3, 6, 1)
        assert load(conn, VENOM, read_venom(VENOM_DUMP)) == (1, 2, 0)
    assert conn.execute("SELECT count(*) FROM ontology_concept").fetchone() == (4,)
    assert conn.execute("SELECT code, parent FROM ontology_is_a").fetchall() == [("2", "1")]
    assert conn.execute(
        "SELECT DISTINCT licence_status FROM knowledge_source WHERE kind = 'ontology'"
    ).fetchall() == [("not_cleared",)]


@pytest.mark.safety
def test_words_are_mapped_exactly_or_not_at_all(conn: psycopg.Connection) -> None:
    load(conn, SNOMED, read_snomed(SNOMED_DUMP))
    load(conn, VENOM, read_venom(VENOM_DUMP))
    found = find_codes(conn, "  FICTITIS ")
    assert [(c.source_id, c.code) for c in found] == [(SNOMED, "1"), (VENOM, "10")]
    assert found[0].kind == "disorder" and found[1].kind == "Diagnosis"
    assert len(find_codes(conn, "cold")) == 2
    assert find_codes(conn, "acute fictitis")[0].code == "2"  # its full name, without "(disorder)"
    assert find_codes(conn, "short name only")[0].code == "5"
    for unknown in ("fictiti", "fictitis of the cat", "%", "", "Retired name", "Old", "Older", "x\x00y"):
        assert find_codes(conn, unknown) == []


def test_an_empty_read_does_not_wipe_what_is_loaded(conn: psycopg.Connection) -> None:
    load(conn, VENOM, read_venom(VENOM_DUMP))
    with pytest.raises(ValueError, match="nothing was read"):
        load(conn, VENOM, CodeSet())
    assert len(find_codes(conn, "fictitis")) == 1


def test_lab_codes_are_read() -> None:
    dump = table(
        "kb.loinc_standard", "loinc_num, long_common_name, status", "1-1|Fictose|ACTIVE", "2-2|Old|DEPRECATED"
    )
    assert read_loinc(dump).names == {"1-1": "Fictose"}
