"""Back up and restore the VetAI databases, using pg_dump / pg_restore inside the Docker container.

Backups go to %LOCALAPPDATA%\\vetai\\backups\\<timestamp>\\ (outside OneDrive): one custom-format dump per
database plus a manifest with row counts and SHA-256 checksums. Row counts are taken in the same
database snapshot as the dump, so they always describe exactly what was dumped.

Usage:
  python scripts/backup.py create                       back up all four databases
  python scripts/backup.py list
  python scripts/backup.py restore <folder> --database vetai_audit [--into NAME] [--force]
                                        [--replace-audit]

Safety rules for restore (security review item 6):
  - the dump file name is fixed by the database name and its checksum must match the manifest;
  - the target must be the same VetAI database or a scratch database (vetai_it_* or vetai_restore_*);
  - a target that already has tables is refused unless --force; replacing the live vetai_audit also
    needs --replace-audit, because it drops the append-only audit table;
  - before anything that already holds data (or any real database) is replaced, the dump is first
    restored into a throwaway vetai_restore_check_* database and its row counts and audit hash chain
    are verified there; a bad dump is refused before the target is touched (re-review item 6);
  - the restore runs in a single transaction, so a pg_restore failure leaves the target unchanged;
  - row counts and the audit hash chain are verified again in the target afterwards.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg import sql

from vetai.audit import verify_chain
from vetai.audit.store import read_all
from vetai.config import AdminSettings, Database, DbRole, get_admin_settings, local_root
from vetai.db import connect

CONTAINER = "vetai-db"
BACKUP_ROOT = local_root() / "backups"
SCRATCH_TARGET = re.compile(r"^vetai_(it|restore)_[a-z0-9_]{1,40}$")
REAL_DATABASES = {d.value for d in Database}


class BackupError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _counts(conn: psycopg.Connection, tables: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in tables:
        row = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()
        counts[table] = int(row[0]) if row else 0
    return counts


def _tables(conn: psycopg.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
    ).fetchall()
    return [r[0] for r in rows]


def row_counts(settings: AdminSettings, dbname: str) -> dict[str, int]:
    """Rows per table in the public schema, read as the superuser."""
    with connect(settings, dbname, DbRole.SUPERUSER) as conn:
        return _counts(conn, _tables(conn))


def dump(settings: AdminSettings, dbname: str, target: Path) -> dict[str, int]:
    """Dump one database and return its row counts, both from one exported snapshot."""
    # Autocommit, so our explicit BEGIN really starts the REPEATABLE READ transaction.
    with connect(settings, dbname, DbRole.SUPERUSER, autocommit=True) as conn:
        conn.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        snapshot_row = conn.execute("SELECT pg_export_snapshot()").fetchone()
        if not snapshot_row:
            raise BackupError("could not export a snapshot")
        counts = _counts(conn, _tables(conn))
        with target.open("wb") as out:
            result = subprocess.run(
                [
                    "docker",
                    "exec",
                    CONTAINER,
                    "pg_dump",
                    "-U",
                    "postgres",
                    "--format=custom",
                    f"--snapshot={snapshot_row[0]}",
                    dbname,
                ],
                stdout=out,
                stderr=subprocess.PIPE,
                check=False,
            )
        conn.execute("COMMIT")
    if result.returncode != 0:
        target.unlink(missing_ok=True)
        raise BackupError(f"pg_dump {dbname} failed: {result.stderr.decode(errors='replace').strip()}")
    return counts


def create(settings: AdminSettings, root: Path = BACKUP_ROOT, databases: list[str] | None = None) -> Path:
    folder = root / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    entries: dict[str, object] = {}
    for dbname in databases or sorted(REAL_DATABASES):
        target = folder / f"{dbname}.dump"
        counts = dump(settings, dbname, target)
        entries[dbname] = {
            "file": target.name,
            "bytes": target.stat().st_size,
            "sha256": _sha256(target),
            "rows": counts,
        }
    manifest = {"created": datetime.now(UTC).isoformat(), "databases": entries}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return folder


def _check_target(source_db: str, target: str) -> None:
    if target in REAL_DATABASES:
        if target != source_db:
            raise BackupError(f"refusing to restore {source_db} into a different real database ({target})")
        return
    if not SCRATCH_TARGET.match(target):
        raise BackupError(
            f"restore target {target!r} must be {source_db} or a vetai_it_*/vetai_restore_* name"
        )


def restore(
    settings: AdminSettings,
    folder: Path,
    source_db: str,
    into: str | None = None,
    force: bool = False,
    replace_audit: bool = False,
) -> None:
    target = into or source_db
    _check_target(source_db, target)
    if target == Database.AUDIT.value and not replace_audit:
        raise BackupError(
            "restoring over the live vetai_audit drops the append-only table; add --replace-audit"
        )

    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    entry = manifest["databases"].get(source_db)
    if entry is None:
        raise BackupError(f"{source_db} is not in this backup")
    if entry.get("file") != f"{source_db}.dump":
        raise BackupError("manifest names an unexpected dump file; refusing to restore")
    dump_file = folder / f"{source_db}.dump"
    if _sha256(dump_file) != entry["sha256"]:
        raise BackupError(f"{dump_file.name} does not match its checksum; refusing to restore")

    try:
        with connect(settings, target, DbRole.SUPERUSER) as conn:
            has_tables = bool(_tables(conn))
    except psycopg.OperationalError as exc:
        # The driver's message is not echoed: it can carry connection details.
        raise BackupError(f"cannot open restore target {target}; create the database first") from exc
    if has_tables and not force:
        raise BackupError(f"{target} already has tables; use --force to restore over it")

    if has_tables or target in REAL_DATABASES:
        # Prove the dump is sound in a throwaway database before the target is replaced.
        check_db = f"vetai_restore_check_{secrets.token_hex(4)}"
        _create_database(settings, check_db)
        try:
            _pg_restore(dump_file, check_db)
            _verify_restored(settings, check_db, entry["rows"])
        finally:
            _drop_database(settings, check_db)

    _pg_restore(dump_file, target)
    _verify_restored(settings, target, entry["rows"])


def _pg_restore(dump_file: Path, target: str) -> None:
    with dump_file.open("rb") as data:
        result = subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                CONTAINER,
                "pg_restore",
                "-U",
                "postgres",
                "--clean",
                "--if-exists",
                "--single-transaction",
                "--exit-on-error",
                "-d",
                target,
            ],
            stdin=data,
            stderr=subprocess.PIPE,
            check=False,
        )
    if result.returncode != 0:
        raise BackupError(
            f"pg_restore into {target} failed: {result.stderr.decode(errors='replace').strip()}"
        )


def _verify_restored(settings: AdminSettings, dbname: str, expected_rows: dict[str, int]) -> None:
    restored = row_counts(settings, dbname)
    if restored != expected_rows:
        raise BackupError(f"row counts differ after restore: expected {expected_rows}, got {restored}")
    if "audit_event" in restored:
        with connect(settings, dbname, DbRole.SUPERUSER) as conn:
            problems = verify_chain(read_all(conn))
        if problems:
            raise BackupError(f"restored audit chain is broken: {problems[0]}")


def _create_database(settings: AdminSettings, name: str) -> None:
    if not SCRATCH_TARGET.match(name):
        raise BackupError(f"refusing to create non-scratch database {name!r}")
    with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(name)))


def _drop_database(settings: AdminSettings, name: str) -> None:
    if not SCRATCH_TARGET.match(name):
        raise BackupError(f"refusing to drop non-scratch database {name!r}")
    with connect(settings, "postgres", DbRole.SUPERUSER, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Back up and restore the VetAI databases")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("create")
    sub.add_parser("list")
    rest = sub.add_parser("restore")
    rest.add_argument("folder", type=Path)
    rest.add_argument("--database", required=True, choices=sorted(REAL_DATABASES))
    rest.add_argument("--into")
    rest.add_argument("--force", action="store_true")
    rest.add_argument("--replace-audit", action="store_true")
    args = parser.parse_args(argv)
    settings = get_admin_settings()
    try:
        if args.command == "create":
            print(f"Backup written to {create(settings)}")
        elif args.command == "list":
            for folder in sorted(BACKUP_ROOT.glob("*")) if BACKUP_ROOT.exists() else []:
                print(folder)
        else:
            restore(settings, args.folder, args.database, args.into, args.force, args.replace_audit)
            print(
                f"Restored {args.database} into {args.into or args.database}; row counts and chain verified."
            )
    except BackupError as exc:
        print(f"Error: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
