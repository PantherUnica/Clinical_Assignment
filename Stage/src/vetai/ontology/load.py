"""Loads the chosen tables of the ontology dumps (P2-T05.2). What was chosen, and why: ontology_audit.md."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

import psycopg

from vetai.ontology.dump import fields, lines

SNOMED, VENOM, LOINC = "snomed-ct", "venom", "loinc"
TITLES = {SNOMED: "SNOMED CT", VENOM: "VeNom codes", LOINC: "LOINC"}
_FULL_NAME, _IS_A = "900000000000003001", "116680003"  # SNOMED CT's own codes

Row = dict[str, str | None]


@dataclass
class CodeSet:
    names: dict[str, str] = field(default_factory=dict)
    kinds: dict[str, str] = field(default_factory=dict)
    terms: set[tuple[str, str]] = field(default_factory=set)
    parents: set[tuple[str, str]] = field(default_factory=set)


def _rows(dump: Iterable[bytes], wanted: frozenset[str]) -> Iterator[tuple[str, Row]]:
    for table, columns, line in lines(dump):
        if line is not None and table in wanted:
            yield table, dict(zip(columns, fields(line), strict=True))


def _text(row: Row, column: str) -> str:
    value = row[column]
    if not value:
        raise ValueError(f"a row has no {column}")
    return value


def read_snomed(dump: Iterable[bytes]) -> CodeSet:
    active: set[str] = set()
    out = CodeSet()
    wanted = frozenset({"snomed.sct2_concept", "snomed.sct2_description", "snomed.sct2_relationship"})
    for table, row in _rows(dump, wanted):
        if row["active"] != "t":
            continue
        if table.endswith("concept"):
            active.add(_text(row, "id"))
        elif table.endswith("description"):
            code, term = _text(row, "concept_id"), _text(row, "term")
            out.terms.add((code, term))
            if row["type_id"] == _FULL_NAME:  # such as "Asthma (disorder)"
                out.names[code] = term
                plain, _, kind = term.rpartition(" (")
                if plain and kind.endswith(")"):
                    out.kinds[code] = kind[:-1]
                    out.terms.add((code, plain))  # the dump has lost some short names, "Hyperthyroidism" too
        elif row["type_id"] == _IS_A:
            out.parents.add((_text(row, "source_id"), _text(row, "destination_id")))
    for code, term in sorted(out.terms):  # some concepts have lost their full name
        out.names.setdefault(code, term)
    out.names = {code: name for code, name in out.names.items() if code in active}
    return out


def read_venom(dump: Iterable[bytes]) -> CodeSet:
    out = CodeSet()
    names = {"terms", "synonyms", "subset", "relationship"}
    for table, row in _rows(dump, frozenset(f"staging.venom_{n}" for n in names)):
        if table.endswith("terms"):
            if row["active"] == "t":
                code = _text(row, "data_dictionary_id")
                out.names[code] = _text(row, "term_name")
                out.terms.add((code, out.names[code]))
        elif table.endswith("synonyms"):
            out.terms.add((_text(row, "data_dictionary_id"), _text(row, "term_label")))
        elif table.endswith("subset"):
            out.kinds[_text(row, "data_dictionary_id")] = _text(row, "subset")
        elif row["relationship_type"] == "is a" and (parent := row["to_data_dictionary_id"]):
            out.parents.add((_text(row, "from_data_dictionary_id"), parent))  # some name no parent code
    return out


def read_loinc(dump: Iterable[bytes]) -> CodeSet:
    out = CodeSet()
    for _, row in _rows(dump, frozenset({"kb.loinc_standard"})):
        if row["status"] == "ACTIVE":
            code = _text(row, "loinc_num")
            out.names[code] = _text(row, "long_common_name")
            out.kinds[code] = "lab test"
            out.terms.add((code, out.names[code]))
    return out


def load(conn: psycopg.Connection, source_id: str, codes: CodeSet) -> tuple[int, int, int]:
    """Replace everything stored for one set, in one transaction. Returns concepts, terms and links."""
    if not codes.names:
        raise ValueError(f"nothing was read for {source_id}")
    known = codes.names.keys()
    terms = [t for t in codes.terms if t[0] in known]
    parents = [p for p in codes.parents if p[0] in known and p[1] in known]
    with conn.transaction(), conn.cursor() as cur:
        for table in ("ontology_is_a", "ontology_term", "ontology_concept"):
            cur.execute(f"DELETE FROM {table} WHERE source_id = %s", (source_id,))  # noqa: S608  fixed names
        cur.execute(
            "INSERT INTO knowledge_source (source_id, kind, title, licence_status)"
            " VALUES (%s, 'ontology', %s, 'not_cleared') ON CONFLICT (source_id) DO NOTHING",
            (source_id, TITLES[source_id]),
        )
        with cur.copy("COPY ontology_concept (source_id, code, name, kind) FROM STDIN") as copy:
            for code, name in codes.names.items():
                copy.write_row((source_id, code, name, codes.kinds.get(code)))
        with cur.copy("COPY ontology_term (source_id, code, term) FROM STDIN") as copy:
            for code, term in terms:
                copy.write_row((source_id, code, term))
        with cur.copy("COPY ontology_is_a (source_id, code, parent) FROM STDIN") as copy:
            for code, parent in parents:
                copy.write_row((source_id, code, parent))
    return len(known), len(terms), len(parents)
