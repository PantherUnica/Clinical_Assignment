"""Database setup and migrations.

Usage (from Stage/):
  python scripts/db.py setup              create roles and the four databases (idempotent)
  python scripts/db.py migrate            apply pending migrations to every database
  python scripts/db.py down [--to N]      undo migrations above version N (default 0); never in production
  python scripts/db.py status             applied and available versions per database
"""

from __future__ import annotations

import argparse
import sys

from vetai.config import Database, get_admin_settings
from vetai.db import migrations
from vetai.db.setup import setup


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VetAI database setup and migrations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup")
    sub.add_parser("migrate")
    down = sub.add_parser("down")
    down.add_argument("--to", type=int, default=0)
    sub.add_parser("status")
    args = parser.parse_args(argv)
    settings = get_admin_settings()

    if args.command == "setup":
        setup(settings)
        print("Roles and databases are in place.")
    elif args.command == "migrate":
        for database in Database:
            done = migrations.upgrade(settings, database)
            print(f"{database.value:<20} applied {done or 'nothing (up to date)'}")
    elif args.command == "down":
        for database in reversed(list(Database)):
            undone = migrations.downgrade(settings, database, args.to)
            print(f"{database.value:<20} undid {undone or 'nothing'}")
    else:
        for name, (applied, available) in migrations.status(settings).items():
            pending = sorted(set(available) - set(applied))
            print(f"{name:<20} applied {applied}  pending {pending}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
