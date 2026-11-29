"""Check docs/traceability.csv against the requirement IDs in the PRD.

Every requirement ID defined in PRD_Documents/PRD.md (families FR, AI, SAF, DP, NFR, UX) and in
PRD_Documents/AI_ML_VALIDATION_SPEC.md (E metrics and S safety scenarios) must have exactly one
well-formed row in the CSV. A task ID given in the CSV must exist in the tasks.md of its phase.

Standard library only. Prints one line per problem and exits 1, or prints a one-line summary and
exits 0.

Usage, from the Stage folder:
    python scripts/check_traceability.py
"""

import argparse
import csv
import re
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

HEADER: tuple[str, ...] = (
    "req_id",
    "family",
    "title",
    "scope",
    "phase",
    "task_id",
    "planned_test",
    "status",
)
FAMILIES: tuple[str, ...] = ("FR", "AI", "SAF", "DP", "NFR", "UX", "E", "S")
SCOPES: frozenset[str] = frozenset({"MVP", "FUTURE"})
STATUSES: frozenset[str] = frozenset({"PLANNED", "IN_PROGRESS", "VERIFIED", "DEFERRED"})

PRD_NAME = "PRD.md"
VALIDATION_NAME = "AI_ML_VALIDATION_SPEC.md"

# Any mention of a requirement ID, anywhere in either document. The word boundaries keep IDs from
# other documents (VD-1, SD-2, RS-3, D-4) from being read as E or S IDs.
MENTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:FR|AI|SAF|DP|NFR|UX)-\d{3}\b"),
    re.compile(r"\b[ES]-\d{1,2}\b"),
)
# Where an ID is defined: a bold bullet in PRD.md, for example "- **FR-001 - Authenticated access.**"
PRD_DEFINITION = re.compile(r"^\s*[-*]\s+\*\*((?:FR|AI|SAF|DP|NFR|UX)-\d{3})\b", re.MULTILINE)
# ... and the first cell of a table row in the validation spec, for example "| E-1 | Retrieval |".
VALIDATION_DEFINITION = re.compile(r"^\|\s*([ES]-\d{1,2})\s*\|", re.MULTILINE)

REQ_ID = re.compile(r"^(FR|AI|SAF|DP|NFR|UX|E|S)-(\d+)$")
PHASE = re.compile(r"^P[0-7]$")
TASK_ID = re.compile(r"^(P\d)-T\d{2}\.\d+$")
TASK_ROW = re.compile(r"^\|\s*(P\d-T\d{2}\.\d+)\s*\|", re.MULTILINE)


def sort_key(req_id: str) -> tuple[int, int, str]:
    """Order IDs by family (FR first, S last), then by number."""
    match = REQ_ID.match(req_id)
    if match is None:
        return (len(FAMILIES), 0, req_id)
    return (FAMILIES.index(match.group(1)), int(match.group(2)), req_id)


@dataclass(frozen=True)
class Requirements:
    """The requirement IDs defined in the two documents, and any problems reading them."""

    defined: frozenset[str]
    problems: tuple[str, ...]


def load_requirements(prd_path: Path, validation_path: Path) -> Requirements:
    """Collect the IDs defined in PRD.md and the validation spec.

    An ID that either document mentions but neither defines is reported as a problem. This also
    catches a change in the definition format, because a definition line always mentions its ID.
    """
    problems: list[str] = []
    texts: list[tuple[Path, str]] = []
    defined: set[str] = set()
    for path, definition in ((prd_path, PRD_DEFINITION), (validation_path, VALIDATION_DEFINITION)):
        if not path.is_file():
            problems.append(f"cannot read {path}: file not found")
            continue
        text = path.read_text(encoding="utf-8")
        found = set(definition.findall(text))
        if not found:
            problems.append(f"{path.name}: no requirement definitions found (has the format changed?)")
        defined |= found
        texts.append((path, text))
    if len(texts) == 2:
        for path, text in texts:
            mentioned = {match for pattern in MENTION_PATTERNS for match in pattern.findall(text)}
            for req_id in sorted(mentioned - defined, key=sort_key):
                problems.append(f"{path.name} mentions {req_id} but neither document defines it")
    return Requirements(frozenset(defined), tuple(problems))


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def parse_phase_folders(text: str) -> dict[str, str]:
    """Read the phase table of Stage/tasks.md: phase ID to folder, relative to the Stage folder."""
    folders: dict[str, str] = {}
    columns: tuple[int, int] | None = None
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            columns = None  # a table ended
            continue
        cells = _cells(line)
        if columns is None:
            if "Phase" in cells and "Folder" in cells:
                columns = (cells.index("Phase"), cells.index("Folder"))
            continue
        phase_col, folder_col = columns
        if len(cells) > max(phase_col, folder_col) and PHASE.match(cells[phase_col]):
            folders[cells[phase_col]] = cells[folder_col]
    return folders


class TaskIndex:
    """Looks up task IDs in each phase's tasks.md, reading each file at most once."""

    def __init__(self, stage_root: Path) -> None:
        self._stage_root = stage_root
        self._folders: dict[str, str] | None = None
        self._tasks: dict[str, frozenset[str]] = {}

    def _phase_folders(self) -> dict[str, str] | None:
        if self._folders is None:
            stage_tasks = self._stage_root / "tasks.md"
            if not stage_tasks.is_file():
                return None
            self._folders = parse_phase_folders(stage_tasks.read_text(encoding="utf-8"))
        return self._folders

    def problem(self, phase: str, task_id: str) -> str | None:
        """Return why task_id is not a task of phase, or None when it is."""
        folders = self._phase_folders()
        if folders is None:
            return f"cannot check task_id {task_id}: {self._stage_root / 'tasks.md'} not found"
        folder = folders.get(phase)
        if folder is None:
            return f"task_id {task_id}: phase {phase} has no folder in the phase table of tasks.md"
        tasks_path = self._stage_root / folder / "tasks.md"
        if not tasks_path.is_file():
            return f"task_id {task_id}: {folder}/tasks.md does not exist (phase {phase} is not planned yet)"
        ids = self._tasks.get(phase)
        if ids is None:
            ids = frozenset(TASK_ROW.findall(tasks_path.read_text(encoding="utf-8")))
            self._tasks[phase] = ids
        if task_id not in ids:
            return f"task_id {task_id} is not a task in {folder}/tasks.md"
        return None


@dataclass
class CheckResult:
    """Problems found, plus counts for the summary line."""

    problems: list[str] = field(default_factory=list)
    rows: int = 0
    families: Counter[str] = field(default_factory=Counter)
    scopes: Counter[str] = field(default_factory=Counter)

    def summary(self) -> str:
        families = " ".join(f"{name} {self.families[name]}" for name in FAMILIES)
        scopes = " ".join(f"{name} {count}" for name, count in sorted(self.scopes.items()))
        return f"traceability OK: {self.rows} requirements mapped ({families}; {scopes})"


def read_csv_rows(csv_path: Path, problems: list[str]) -> list[tuple[int, list[str]]] | None:
    """Return (line number, cells) for every data row, or None if the file cannot be used."""
    if not csv_path.is_file():
        problems.append(f"cannot read {csv_path}: file not found")
        return None
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            rows = [(reader.line_num, cells) for cells in reader]
    except csv.Error as error:
        problems.append(f"{csv_path.name}: not valid CSV ({error})")
        return None
    if not rows:
        problems.append(f"{csv_path.name}: file is empty")
        return None
    header = rows[0][1]
    if tuple(header) != HEADER:
        problems.append(
            f"{csv_path.name}: header must be exactly {','.join(HEADER)}; found {','.join(header)}"
        )
        return None
    return rows[1:]


def _row_problems(cells: list[str], defined: frozenset[str], tasks: TaskIndex) -> list[str]:
    req_id, family, title, scope, phase, task_id, planned_test, status = (cell.strip() for cell in cells)
    found: list[str] = []
    match = REQ_ID.match(req_id)
    if match is None:
        found.append(f"req_id {req_id!r} is not a requirement ID")
    elif req_id not in defined:
        found.append(f"req_id {req_id} is not defined in {PRD_NAME} or {VALIDATION_NAME}")
    if family not in FAMILIES:
        found.append(f"unknown family {family!r} (allowed: {', '.join(FAMILIES)})")
    elif match is not None and match.group(1) != family:
        found.append(f"family {family} does not match the req_id prefix {match.group(1)}")
    if not title:
        found.append("title is empty")
    if scope not in SCOPES:
        found.append(f"unknown scope {scope!r} (allowed: {', '.join(sorted(SCOPES))})")
    if not phase:
        if scope == "MVP":
            found.append("MVP requirement has no phase")
    elif not PHASE.match(phase):
        found.append(f"phase {phase!r} is not one of P0 to P7")
    if task_id:
        task_match = TASK_ID.match(task_id)
        if task_match is None:
            found.append(f"task_id {task_id!r} is not in the form P<n>-T<nn>.<n>")
        elif task_match.group(1) != phase:
            found.append(f"task_id {task_id} belongs to phase {task_match.group(1)}, not {phase or 'empty'}")
        else:
            task_problem = tasks.problem(phase, task_id)
            if task_problem is not None:
                found.append(task_problem)
    if not planned_test:
        found.append("planned_test is empty")
    if status not in STATUSES:
        found.append(f"unknown status {status!r} (allowed: {', '.join(sorted(STATUSES))})")
    return found


def check_traceability(
    csv_path: Path, prd_path: Path, validation_path: Path, stage_root: Path
) -> CheckResult:
    """Check the CSV against both documents and the phase trackers under stage_root."""
    result = CheckResult()
    requirements = load_requirements(prd_path, validation_path)
    result.problems.extend(requirements.problems)
    rows = read_csv_rows(csv_path, result.problems)
    if rows is None:
        return result
    tasks = TaskIndex(stage_root)
    first_line: dict[str, int] = {}
    for line, cells in rows:
        where = f"{csv_path.name} line {line}"
        if len(cells) != len(HEADER):
            result.problems.append(f"{where}: expected {len(HEADER)} columns, found {len(cells)}")
            continue
        result.rows += 1
        req_id, family, scope = cells[0].strip(), cells[1].strip(), cells[3].strip()
        result.families[family] += 1
        result.scopes[scope] += 1
        if req_id in first_line:
            result.problems.append(f"{where}: duplicate req_id {req_id} (first on line {first_line[req_id]})")
        else:
            first_line[req_id] = line
        for problem in _row_problems(cells, requirements.defined, tasks):
            result.problems.append(f"{where} ({req_id}): {problem}")
    for req_id in sorted(requirements.defined - first_line.keys(), key=sort_key):
        source = VALIDATION_NAME if req_id[0] in "ES" else PRD_NAME
        result.problems.append(f"{req_id} is defined in {source} but has no row in {csv_path.name}")
    return result


def main(argv: Sequence[str] | None = None) -> int:
    stage_root = Path(__file__).resolve().parents[1]
    prd_dir_default = Path(__file__).resolve().parents[2] / "PRD_Documents"
    parser = argparse.ArgumentParser(description="Check docs/traceability.csv against the PRD.")
    parser.add_argument("--csv", type=Path, default=stage_root / "docs" / "traceability.csv")
    parser.add_argument("--prd-dir", type=Path, default=prd_dir_default)
    parser.add_argument("--stage-root", type=Path, default=stage_root)
    args = parser.parse_args(argv)
    csv_path: Path = args.csv
    prd_dir: Path = args.prd_dir
    root: Path = args.stage_root

    result = check_traceability(csv_path, prd_dir / PRD_NAME, prd_dir / VALIDATION_NAME, root)
    if result.problems:
        print(f"traceability FAILED: {len(result.problems)} problem(s)")
        for problem in result.problems:
            print(f"  - {problem}")
        return 1
    print(result.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
