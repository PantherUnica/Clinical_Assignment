"""The version of the knowledge base, for the audit trail (P2-T08.1).

    python scripts/knowledge_version.py            write corpus/version.json
    python scripts/knowledge_version.py --check    exit 1 if the database is not that version
    python scripts/knowledge_version.py --check --database vetai_restore_x     the same, for a restored copy

To roll back: scripts/backup.py restore, then check out the version.json of that time and run --check.
"""

from __future__ import annotations

import argparse
import json

from vetai.config import STAGE_DIR, Database, DbRole, get_admin_settings
from vetai.db import connect
from vetai.knowledge.version import knowledge_version

FILE = STAGE_DIR / "corpus" / "version.json"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--database", default=Database.KNOWLEDGE.value)
    args = parser.parse_args()
    with connect(get_admin_settings(), args.database, DbRole.SUPERUSER) as conn:
        now = knowledge_version(conn)
    print(json.dumps(now, indent=2))
    if not args.check:
        FILE.write_text(json.dumps(now, indent=2) + "\n", encoding="utf-8", newline="\n")
        return 0
    same = now == json.loads(FILE.read_text(encoding="utf-8"))
    print("same as corpus/version.json" if same else "DIFFERENT from corpus/version.json")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
