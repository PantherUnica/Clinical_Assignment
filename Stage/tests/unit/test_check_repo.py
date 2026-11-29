"""Repo hygiene check: planted secrets and forbidden files must be caught."""

from __future__ import annotations

from pathlib import Path

import pytest

import check_repo  # on sys.path via tests/conftest.py

pytestmark = pytest.mark.unit

STAGE = Path(__file__).resolve().parents[2]


def _write(root: Path, name: str, content: str | bytes) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    return path


def test_clean_files_pass(tmp_path: Path) -> None:
    files = [_write(tmp_path, "src/ok.py", "x = 1\n"), _write(tmp_path, ".env.example", "KEY=CHANGE_ME\n")]
    assert check_repo.scan(files, tmp_path) == []


def test_planted_api_key_is_caught(tmp_path: Path) -> None:
    fake_key = "sk-" + "a1B2" * 12  # built at runtime so this test file itself stays clean
    files = [_write(tmp_path, "src/config.py", f'KEY = "{fake_key}"\n')]
    problems = check_repo.scan(files, tmp_path)
    assert len(problems) == 1
    assert "secret" in problems[0].reason


def test_password_in_connection_string_is_caught(tmp_path: Path) -> None:
    url = "postgresql://vetai_app:" + "hunter22" + "@127.0.0.1/vetai"
    files = [_write(tmp_path, "notes.md", url)]
    assert len(check_repo.scan(files, tmp_path)) == 1


def test_placeholder_password_is_allowed(tmp_path: Path) -> None:
    files = [_write(tmp_path, "README.md", "postgresql://vetai_app:CHANGE_ME@127.0.0.1/vetai")]
    assert check_repo.scan(files, tmp_path) == []


def test_pdf_is_caught(tmp_path: Path) -> None:
    files = [_write(tmp_path, "books/plumbs.pdf", b"%PDF-1.7 fake")]
    problems = check_repo.scan(files, tmp_path)
    assert [p.reason for p in problems] == ["forbidden file type (book or document file)"]


def test_env_file_is_caught(tmp_path: Path) -> None:
    files = [_write(tmp_path, ".env", "VETAI_DB_APP_PASSWORD=whatever\n")]
    assert "environment file" in check_repo.scan(files, tmp_path)[0].reason


def test_large_file_is_caught(tmp_path: Path) -> None:
    files = [_write(tmp_path, "data.json", "x" * (check_repo.MAX_BYTES + 1))]
    assert "over the" in check_repo.scan(files, tmp_path)[0].reason


def test_real_stage_folder_is_clean() -> None:
    problems = check_repo.scan(check_repo.candidate_files(STAGE), STAGE)
    assert problems == [], "\n".join(str(p) for p in problems)
