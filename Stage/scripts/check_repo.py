"""Repo hygiene check: stop secrets, book files and large files from being committed.

Scans every file in Stage/ that git would track (tracked plus untracked-but-not-ignored).
Fails (exit 1) on:
  - a forbidden file type (PDF, model weights, database dumps, archives, indexes);
  - a .env file other than .env.example;
  - a file larger than MAX_BYTES;
  - text that looks like a secret (API keys, private keys, passwords in connection strings).

Usage:  python scripts/check_repo.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1]
MAX_BYTES = 2_000_000

FORBIDDEN_SUFFIXES = {
    ".pdf": "book or document file",
    ".gguf": "model weights",
    ".safetensors": "model weights",
    ".pt": "model weights",
    ".pth": "model weights",
    ".onnx": "model weights",
    ".ckpt": "model weights",
    ".sql": "database dump",
    ".dump": "database dump",
    ".sqlite3": "database file",
    ".parquet": "data file",
    ".zip": "archive",
    ".tar": "archive",
    ".gz": "archive",
}

SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "OpenAI-style key": re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "Hugging Face token": re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    "password in connection string": re.compile(r"postgres(?:ql)?://[^:\s/]+:(?!CHANGE_ME@)[^@\s]{3,}@"),
}

TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".toml",
    ".yml",
    ".yaml",
    ".json",
    ".txt",
    ".csv",
    ".ps1",
    ".sh",
    ".cfg",
    ".ini",
    ".env",
    ".example",
    ".sql",
    ".html",
    ".js",
    ".ts",
    ".tsx",
    ".css",
    "",
}


@dataclass(frozen=True)
class Problem:
    path: str
    reason: str

    def __str__(self) -> str:
        return f"{self.path}: {self.reason}"


def candidate_files(root: Path) -> list[Path]:
    """Files git would track under root. Falls back to walking the tree if git is unavailable."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "."],
            cwd=root,
            capture_output=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        skip = {".git", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache", ".venv"}
        return [p for p in root.rglob("*") if p.is_file() and not skip & set(p.parts)]
    return [root / name for name in out.decode("utf-8").split("\0") if name]


_MIGRATION = re.compile(r"^migrations/vetai_[a-z_]+/\d{4}_[a-z0-9_]+\.(up|down)\.sql$")


def is_migration(rel: str) -> bool:
    """Schema migrations are source code, not dumps: allowed, but still scanned for secrets."""
    return bool(_MIGRATION.match(rel))


def scan(files: Iterable[Path], root: Path) -> list[Problem]:
    problems: list[Problem] = []
    for path in files:
        if not path.is_file():
            continue  # deleted in the working tree
        rel = path.relative_to(root).as_posix()
        suffix = path.suffix.lower()
        name = path.name.lower()
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            problems.append(Problem(rel, "environment file with secrets; only .env.example may be committed"))
            continue
        if suffix in FORBIDDEN_SUFFIXES and not is_migration(rel):
            problems.append(Problem(rel, f"forbidden file type ({FORBIDDEN_SUFFIXES[suffix]})"))
            continue
        size = path.stat().st_size
        if size > MAX_BYTES:
            problems.append(Problem(rel, f"file is {size:,} bytes, over the {MAX_BYTES:,} byte limit"))
            continue
        if suffix not in TEXT_SUFFIXES and not name.startswith(".env"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in SECRET_PATTERNS.items():
            if pattern.search(text):
                problems.append(Problem(rel, f"looks like a secret ({label})"))
    return problems


def main() -> int:
    problems = scan(candidate_files(STAGE), STAGE)
    if problems:
        print(f"Repo hygiene: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("Repo hygiene OK: no secrets, book files, weights, dumps or oversized files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
