"""List what is in the ontology dumps: tables, columns and row counts (P2-T05.1). Reads, never writes them.

python scripts/audit_ontology.py
"""

from __future__ import annotations

from pathlib import Path

from vetai.ontology.dump import lines

DUMPS = Path(__file__).resolve().parents[2] / "SQL_Dump"


def main() -> int:
    for path in sorted(p for p in DUMPS.rglob("*.sql") if p.is_file()):
        rows: dict[str, int] = {}
        size: dict[str, int] = {}
        columns: dict[str, tuple[str, ...]] = {}
        with path.open("rb") as source:
            for table, names, line in lines(source):
                if line is None:
                    columns[table] = names
                    rows.setdefault(table, 0)
                    size.setdefault(table, 0)
                else:
                    rows[table] += 1
                    size[table] += len(line)
        print(f"\n{path.name}: {len(rows)} tables")
        for table in sorted(rows, key=lambda t: -rows[t]):
            print(f"{rows[table]:>12,} rows {size[table] / 1e6:>9,.0f} MB  {table} {columns[table]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
