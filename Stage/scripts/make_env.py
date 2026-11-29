"""Create the local env file from .env.example with freshly generated database passwords.

The file goes OUTSIDE OneDrive: %LOCALAPPDATA%\\vetai\\.env by default, or the path in VETAI_ENV_FILE
(security review item 5). Passwords are written to the file and never printed. The file is created
exclusively: an existing file is never overwritten.

Usage:  python scripts/make_env.py
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

from vetai.config import env_file_path

STAGE = Path(__file__).resolve().parents[1]
PASSWORD_KEYS = ("VETAI_DB_SUPERUSER_PASSWORD", "VETAI_DB_MIGRATOR_PASSWORD", "VETAI_DB_APP_PASSWORD")


def render(template: str) -> str:
    lines = []
    for line in template.splitlines():
        key = line.split("=", 1)[0].strip()
        if key in PASSWORD_KEYS:
            line = f"{key}={secrets.token_urlsafe(24)}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def write_new(target: Path, template: str) -> bool:
    """Create `target` exclusively. Returns False if it already exists."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as handle:
            handle.write(render(template))
    except FileExistsError:
        return False
    return True


def main() -> int:
    target = env_file_path()
    template = (STAGE / ".env.example").read_text(encoding="utf-8")
    if not write_new(target, template):
        print(f"{target} already exists; not touching it.")
        return 1
    print(f"Wrote {target} with new random database passwords (not shown).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
