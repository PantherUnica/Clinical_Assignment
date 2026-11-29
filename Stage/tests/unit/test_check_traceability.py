"""Unit tests for scripts/check_traceability.py."""

import csv
from collections.abc import Sequence
from pathlib import Path

import pytest

import check_traceability as ct  # on sys.path via tests/conftest.py

pytestmark = pytest.mark.unit

STAGE = Path(__file__).resolve().parents[2]

PRD_TEXT = """\
# PRD

## 10 Functional Requirements

- **FR-001 - Authenticated access.** Only credentialed vets.
  **AC:** see FR-001 and SAF-002.
- **SAF-002 - Species safety.** No dose without a confirmed species.
"""

VALIDATION_TEXT = """\
# Validation

| # | Area | How to test |
|---|---|---|
| E-1 | Retrieval quality | curated set |

| ID | Scenario | Test method |
|---|---|---|
| S-1 | Uncertain species | assert needs_clarification |

Ranges such as S-1..S-1 and E-1..E-1, and IDs from other documents such as D-4, VD-1, SD-2 and RS-3,
are not new requirements. This document also mentions FR-001 and SAF-002 from the PRD.
"""

STAGE_TASKS_TEXT = """\
# Stage tasks

| Phase | Name | Folder | Status | Exit test |
|---|---|---|---|---|
| P0 | Foundation | phases/phase_0_foundation | IN_PROGRESS | stack starts |
| P1 | Trust core | phases/phase_1_trust_core | TODO | claims rejected |

| ID | Blocker | Owner | Needed by | Status |
|---|---|---|---|---|
| VET-1 | A veterinarian | UNASSIGNED | P1 | OPEN |
"""

PHASE_0_TASKS_TEXT = """\
# Phase 0 tasks

| ID | Task | Owner | Depends | Status | Review | Evidence |
|---|---|---|---|---|---|---|
| P0-T05.2 | Response contract | Claude | - | TODO | User | |
| P0-T06.2 | Audit writer | Claude | - | TODO | User | |
"""

CLEAN_ROWS: tuple[tuple[str, ...], ...] = (
    ("FR-001", "FR", "Authenticated access", "MVP", "P5", "", "T-AUTH-01", "PLANNED"),
    ("SAF-002", "SAF", "Species safety", "MVP", "P0", "P0-T05.2", "T-SAF-02", "IN_PROGRESS"),
    ("E-1", "E", "Retrieval quality", "MVP", "P1", "", "Curated set", "VERIFIED"),
    ("S-1", "S", "Uncertain species", "FUTURE", "", "", "Assert needs_clarification", "DEFERRED"),
)


class FakeRepo:
    """A tiny repository layout: PRD_Documents/ next to Stage/, as in the real repo."""

    def __init__(self, root: Path) -> None:
        self.prd_dir = root / "PRD_Documents"
        self.stage = root / "Stage"
        self.csv_path = self.stage / "docs" / "traceability.csv"
        self.prd_path = self.prd_dir / "PRD.md"
        self.prd_dir.mkdir()
        (self.stage / "docs").mkdir(parents=True)
        (self.stage / "phases" / "phase_0_foundation").mkdir(parents=True)
        self.prd_path.write_text(PRD_TEXT, encoding="utf-8")
        (self.prd_dir / "AI_ML_VALIDATION_SPEC.md").write_text(VALIDATION_TEXT, encoding="utf-8")
        (self.stage / "tasks.md").write_text(STAGE_TASKS_TEXT, encoding="utf-8")
        tasks_path = self.stage / "phases" / "phase_0_foundation" / "tasks.md"
        tasks_path.write_text(PHASE_0_TASKS_TEXT, encoding="utf-8")
        self.write_csv(CLEAN_ROWS)

    def write_csv(self, rows: Sequence[Sequence[str]], header: Sequence[str] = ct.HEADER) -> None:
        with self.csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)

    def replace(self, target: str, /, **changes: str) -> None:
        """Rewrite the CSV with the clean row for `target` changed, column by column."""
        rows = []
        for row in CLEAN_ROWS:
            values = dict(zip(ct.HEADER, row, strict=True))
            if values["req_id"] == target:
                values.update(changes)
            rows.append([values[name] for name in ct.HEADER])
        self.write_csv(rows)

    def problems(self) -> list[str]:
        result = ct.check_traceability(
            self.csv_path, self.prd_path, self.prd_dir / "AI_ML_VALIDATION_SPEC.md", self.stage
        )
        return list(result.problems)

    def cli_args(self) -> list[str]:
        return ["--csv", str(self.csv_path), "--prd-dir", str(self.prd_dir), "--stage-root", str(self.stage)]


@pytest.fixture
def repo(tmp_path: Path) -> FakeRepo:
    return FakeRepo(tmp_path)


def _has(problems: list[str], *fragments: str) -> bool:
    return any(all(fragment in problem for fragment in fragments) for problem in problems)


def test_clean_tree_passes(repo: FakeRepo) -> None:
    assert repo.problems() == []


def test_only_defined_ids_are_required(repo: FakeRepo) -> None:
    requirements = ct.load_requirements(repo.prd_path, repo.prd_dir / "AI_ML_VALIDATION_SPEC.md")
    assert requirements.defined == {"FR-001", "SAF-002", "E-1", "S-1"}
    assert requirements.problems == ()


def test_missing_requirement_fails(repo: FakeRepo) -> None:
    repo.write_csv([row for row in CLEAN_ROWS if row[0] != "E-1"])
    problems = repo.problems()
    assert _has(problems, "E-1", "AI_ML_VALIDATION_SPEC.md", "has no row")
    assert len(problems) == 1


def test_missing_prd_requirement_fails(repo: FakeRepo) -> None:
    repo.write_csv([row for row in CLEAN_ROWS if row[0] != "FR-001"])
    assert _has(repo.problems(), "FR-001", "PRD.md", "has no row")


def test_unknown_task_id_fails(repo: FakeRepo) -> None:
    repo.replace("SAF-002", task_id="P0-T99.9")
    assert _has(repo.problems(), "P0-T99.9", "is not a task in phases/phase_0_foundation/tasks.md")


def test_malformed_task_id_fails(repo: FakeRepo) -> None:
    repo.replace("SAF-002", task_id="T05.2")
    assert _has(repo.problems(), "'T05.2'", "not in the form")


def test_task_id_from_another_phase_fails(repo: FakeRepo) -> None:
    repo.replace("E-1", task_id="P0-T05.2")
    assert _has(repo.problems(), "P0-T05.2", "belongs to phase P0, not P1")


def test_task_id_in_unplanned_phase_fails(repo: FakeRepo) -> None:
    repo.replace("E-1", task_id="P1-T01.1")
    assert _has(repo.problems(), "P1-T01.1", "does not exist", "not planned yet")


def test_mvp_row_without_phase_fails(repo: FakeRepo) -> None:
    repo.replace("FR-001", phase="")
    problems = repo.problems()
    assert _has(problems, "FR-001", "MVP requirement has no phase")
    assert len(problems) == 1


def test_future_row_without_phase_passes(repo: FakeRepo) -> None:
    repo.replace("S-1", scope="FUTURE", phase="")
    assert repo.problems() == []


def test_duplicate_req_id_fails(repo: FakeRepo) -> None:
    repo.write_csv([*CLEAN_ROWS, CLEAN_ROWS[0]])
    assert _has(repo.problems(), "duplicate req_id FR-001", "first on line 2")


@pytest.mark.parametrize(
    ("column", "value", "expected"),
    [
        ("family", "XX", "unknown family 'XX'"),
        ("family", "AI", "family AI does not match the req_id prefix FR"),
        ("scope", "LATER", "unknown scope 'LATER'"),
        ("status", "DONE", "unknown status 'DONE'"),
        ("phase", "P8", "phase 'P8' is not one of P0 to P7"),
        ("phase", "Phase 1", "phase 'Phase 1' is not one of P0 to P7"),
        ("title", "", "title is empty"),
        ("planned_test", "", "planned_test is empty"),
        ("req_id", "FR-050", "req_id FR-050 is not defined"),
        ("req_id", "fr-1", "req_id 'fr-1' is not a requirement ID"),
    ],
)
def test_bad_cell_values_fail(repo: FakeRepo, column: str, value: str, expected: str) -> None:
    repo.replace("FR-001", **{column: value})
    assert _has(repo.problems(), expected)


def test_wrong_column_count_fails(repo: FakeRepo) -> None:
    repo.write_csv([*CLEAN_ROWS, ("FR-001", "FR", "Too short")])
    assert _has(repo.problems(), "line 6", "expected 8 columns, found 3")


def test_wrong_header_fails(repo: FakeRepo) -> None:
    repo.write_csv(CLEAN_ROWS, header=("id", *ct.HEADER[1:]))
    assert _has(repo.problems(), "header must be exactly req_id,family")


def test_id_mentioned_but_never_defined_fails(repo: FakeRepo) -> None:
    repo.prd_path.write_text(PRD_TEXT + "\nThis relates to FR-099 and S-11.\n", encoding="utf-8")
    problems = repo.problems()
    assert _has(problems, "PRD.md mentions FR-099 but neither document defines it")
    assert _has(problems, "PRD.md mentions S-11 but neither document defines it")


def test_missing_document_fails(repo: FakeRepo) -> None:
    repo.prd_path.unlink()
    assert _has(repo.problems(), "PRD.md", "file not found")


def test_phase_folders_come_from_the_phase_table_only() -> None:
    assert ct.parse_phase_folders(STAGE_TASKS_TEXT) == {
        "P0": "phases/phase_0_foundation",
        "P1": "phases/phase_1_trust_core",
    }


def test_main_exit_codes(repo: FakeRepo, capsys: pytest.CaptureFixture[str]) -> None:
    assert ct.main(repo.cli_args()) == 0
    assert capsys.readouterr().out.startswith("traceability OK: 4 requirements mapped")

    repo.replace("FR-001", phase="")
    assert ct.main(repo.cli_args()) == 1
    output = capsys.readouterr().out
    assert output.startswith("traceability FAILED: 1 problem(s)")
    assert "MVP requirement has no phase" in output


def test_real_repository_has_no_problems() -> None:
    prd_dir = STAGE.parent / "PRD_Documents"
    result = ct.check_traceability(
        STAGE / "docs" / "traceability.csv",
        prd_dir / "PRD.md",
        prd_dir / "AI_ML_VALIDATION_SPEC.md",
        STAGE,
    )
    assert result.problems == []
    assert result.rows > 0
