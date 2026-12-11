"""Load SNOMED CT, VeNom and LOINC from the dumps (P2-T05.2). Reads the dumps, never writes them.

python scripts/load_ontology.py
"""

from __future__ import annotations

from pathlib import Path

from vetai.config import Database, DbRole, get_admin_settings
from vetai.db import connect
from vetai.ontology.load import LOINC, SNOMED, VENOM, load, read_loinc, read_snomed, read_venom

DUMPS = Path(__file__).resolve().parents[2] / "SQL_Dump"
_SNOMED_FILE = "kb_snomed_backup_20260609_100806.sql"
_OTHER_FILE = "venom_loinc_codes_backup_20260610_114941.sql"


def main() -> int:
    plan = (
        (VENOM, read_venom, _OTHER_FILE),
        (LOINC, read_loinc, _OTHER_FILE),
        (SNOMED, read_snomed, _SNOMED_FILE),
    )
    for source_id, read, name in plan:
        with (DUMPS / name / name).open("rb") as dump:
            codes = read(dump)
        with connect(get_admin_settings(), Database.KNOWLEDGE, DbRole.MIGRATOR) as conn:
            concepts, terms, links = load(conn, source_id, codes)
        print(f"{source_id}: {concepts:,} concepts, {terms:,} names, {links:,} links", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
