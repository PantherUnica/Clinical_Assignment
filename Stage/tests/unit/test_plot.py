"""plot.py: reads trackers, reports problems, and only offers tasks whose dependencies are verified."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import plot  # on sys.path via tests/conftest.py
import pytest

pytestmark = pytest.mark.unit

STAGE = Path(__file__).resolve().parents[2]

ROOT_TASKS = """# Stage tasks

## Phases

| Phase | Name | Folder | Status | Exit test |
|---|---|---|---|---|
| P0 | Foundation | phases/p0 | IN_PROGRESS | it works |
| P1 | Trust core | phases/p1 | TODO | it is safe |

## Blockers

| ID | Blocker | Owner | Needed by | Status |
|---|---|---|---|---|
| VET-1 | A vet | UNASSIGNED | P1 | OPEN |
"""

HEADER = "| ID | Task | Owner | Depends | Status | Review | Evidence |\n|---|---|---|---|---|---|---|\n"


def _stage(tmp_path: Path, rows: str, cards: str | None = None) -> Path:
    (tmp_path / "tasks.md").write_text(ROOT_TASKS, encoding="utf-8")
    folder = tmp_path / "phases" / "p0"
    folder.mkdir(parents=True)
    (folder / "tasks.md").write_text("### P0-T01 Setup\n\n" + HEADER + rows, encoding="utf-8")
    if cards is not None:
        (folder / "phase.md").write_text(cards, encoding="utf-8")
    return tmp_path


GOOD_ROWS = (
    "| P0-T01.1 | First | Claude | - | VERIFIED | User | tests pass |\n"
    "| P0-T01.2 | Second | Claude | P0-T01.1 | TODO | User | |\n"
    "| P0-T01.3 | Third | Claude | P0-T01.2 | TODO | User | |\n"
)


def test_clean_trackers_have_no_problems(tmp_path: Path) -> None:
    tracker = plot.load(_stage(tmp_path, GOOD_ROWS))
    assert tracker.problems == []
    assert len(tracker.phases) == 2
    assert [b.id for b in tracker.blockers] == ["VET-1"]


def test_next_only_offers_tasks_with_verified_dependencies(tmp_path: Path) -> None:
    tracker = plot.load(_stage(tmp_path, GOOD_ROWS))
    assert [t.id for t in plot.next_tasks(tracker)] == ["P0-T01.2"]


def test_malformed_row_is_reported_not_skipped(tmp_path: Path) -> None:
    rows = GOOD_ROWS + "| P0-T01.4 | Missing cells | Claude | - | TODO |\n"
    tracker = plot.load(_stage(tmp_path, rows))
    assert any("needs 7 cells" in p for p in tracker.problems)


def test_unknown_dependency_and_status_are_reported(tmp_path: Path) -> None:
    rows = "| P0-T01.1 | First | Claude | P0-T09.9 | DONEISH | User | |\n"
    problems = plot.load(_stage(tmp_path, rows)).problems
    assert any("unknown task P0-T09.9" in p for p in problems)
    assert any("unknown status 'DONEISH'" in p for p in problems)


def test_verified_without_evidence_is_reported(tmp_path: Path) -> None:
    rows = "| P0-T01.1 | First | Claude | - | VERIFIED | User | |\n"
    assert any("records no evidence" in p for p in plot.load(_stage(tmp_path, rows)).problems)


def test_cycle_is_reported(tmp_path: Path) -> None:
    rows = (
        "| P0-T01.1 | A | Claude | P0-T01.2 | TODO | User | |\n"
        "| P0-T01.2 | B | Claude | P0-T01.1 | TODO | User | |\n"
    )
    assert any("cycle" in p for p in plot.load(_stage(tmp_path, rows)).problems)


def test_card_and_row_mismatch_is_reported(tmp_path: Path) -> None:
    cards = "### P0-T01.1 First\n### P0-T01.2 Second\n### P0-T01.9 Orphan card\n"
    problems = plot.load(_stage(tmp_path, GOOD_ROWS, cards)).problems
    assert any("P0-T01.9 in phase.md has no row" in p for p in problems)
    assert any("P0-T01.3 in tasks.md has no card" in p for p in problems)


def test_check_mode_exit_codes(tmp_path: Path) -> None:
    assert plot.main(["--check", "--stage", str(_stage(tmp_path, GOOD_ROWS))]) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    assert plot.main(["--check", "--stage", str(_stage(bad, "| P0-T01.1 | x | y |\n"))]) == 1


def test_diagram_is_written(tmp_path: Path) -> None:
    stage = _stage(tmp_path, GOOD_ROWS)
    assert plot.main(["--diagram", "--stage", str(stage)]) == 0
    text = (stage / "docs" / "FLOW.md").read_text(encoding="utf-8")
    assert "flowchart LR" in text and "P0_T01_1 --> P0_T01_2" in text


def test_real_trackers_are_valid() -> None:
    problems = plot.load(STAGE).problems
    assert problems == [], "\n".join(problems)


def test_runs_with_no_third_party_packages() -> None:
    """plot.py must work before setup: run it with -I (isolated, no site packages)."""
    result = subprocess.run(
        [sys.executable, "-I", "-S", str(STAGE / "plot.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
