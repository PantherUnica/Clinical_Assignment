"""The plot of the VetAI build: what happens, in what order, and where we stand.

Run from anywhere (standard library only, works before any setup):

    python plot.py             build flow, phase status, blockers, next tasks
    python plot.py --product   the question flow of the finished product, and which phase builds each step
    python plot.py --diagram   rewrite docs/FLOW.md (Mermaid diagrams) from the trackers
    python plot.py --check     validate the trackers; exit code 1 on any problem

Status is never stored here. It is read from Stage/tasks.md (phases, blockers) and from each phase's
tasks.md (tasks). This file holds only the fixed sequence of the build and of the product.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

STAGE = Path(__file__).resolve().parent

STATUSES = ("TODO", "IN_PROGRESS", "IN_REVIEW", "CHANGES_REQUESTED", "VERIFIED", "BLOCKED")
BLOCKER_STATUSES = ("OPEN", "RESOLVED")
MARK = {
    "TODO": "[ ]",
    "IN_PROGRESS": "[>]",
    "IN_REVIEW": "[?]",
    "CHANGES_REQUESTED": "[~]",
    "VERIFIED": "[x]",
    "BLOCKED": "[!]",
}

# The question flow of the finished product (PRODUCT_FLOW_SPEC.md, Flow 1 and 2, and the corrected
# baseline path in VALIDATION_AND_BASELINE.md section 12.3), with the phase that builds each step.
PRODUCT_FLOW: tuple[tuple[str, str, str], ...] = (
    ("Vet logs in; request authenticated and audited", "P5", "FR-001, FR-022"),
    ("Patient, species and context loaded", "P5", "FR-002, FR-003"),
    ("Scope guardrail: out of scope returns out_of_scope", "P4", "FR-021"),
    ("Species detection: unclear species returns needs_clarification", "P4", "FR-004, SAF-002"),
    ("Concept mapping to SNOMED CT, VeNom, LOINC", "P4", "FR-005"),
    ("Question split into sub-questions", "P4", "FR-006"),
    ("DAT root dispatches children in parallel (parent to child only)", "P4", "FR-007, AI-005"),
    ("Children retrieve: textbooks, literature, ontology, pharmacology, specialist", "P2", "FR-008..011"),
    ("Provenance captured for every passage", "P2", "NFR-009"),
    ("Synthesis: ranked evidence, claims, confidence, conflicts", "P4", "FR-012, FR-020"),
    ("Verification gate (deterministic); nothing survives returns no_evidence", "P1", "FR-013, AI-007"),
    ("Safety and grounding; verifier or safety down means blocked (fail closed)", "P1", "SAF-001, SAF-009"),
    ("Local model writes over verified claims only", "P3", "FR-014, AI-001"),
    ("Written text re-checked against verified claims", "P1", "SAF-005"),
    ("Cited answer with confidence and flags returned", "P0", "FR-015"),
    ("Optional SOAP note: draft, vet review, save with edit record", "P5", "FR-016..018, SAF-006"),
)

PHASE_ROW = re.compile(r"^\|\s*(P\d)\s*\|")
TASK_ROW = re.compile(r"^\|\s*(P\d-T\d{2}\.\d+)\s*\|")
GROUP_HEADING = re.compile(r"^###\s+(P\d-T\d{2})\s+(.+?)\s*$")
CARD_HEADING = re.compile(r"^###\s+(P\d-T\d{2}\.\d+)\b")
BLOCKER_ROW = re.compile(r"^\|\s*([A-Z]{2,5}-\d+)\s*\|")


@dataclass
class Task:
    id: str
    title: str
    owner: str
    depends: list[str]
    status: str
    review: str
    evidence: str
    group: str


@dataclass
class Phase:
    id: str
    name: str
    folder: str
    status: str
    exit_test: str
    groups: dict[str, str] = field(default_factory=dict)
    tasks: list[Task] = field(default_factory=list)
    planned: bool = False


@dataclass
class Blocker:
    id: str
    text: str
    owner: str
    needed_by: str
    status: str


@dataclass
class Tracker:
    phases: list[Phase]
    blockers: list[Blocker]
    problems: list[str]

    def all_tasks(self) -> dict[str, Task]:
        return {t.id: t for p in self.phases for t in p.tasks}

    def active_phase(self) -> Phase | None:
        for phase in self.phases:
            if phase.status != "VERIFIED":
                return phase
        return None


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _read(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def load(stage: Path = STAGE) -> Tracker:
    """Read every tracker. Problems are collected, never silently skipped."""
    problems: list[str] = []
    phases: list[Phase] = []
    blockers: list[Blocker] = []
    root_tasks = stage / "tasks.md"
    if not root_tasks.exists():
        return Tracker([], [], [f"missing {root_tasks}"])

    in_blockers = False
    for n, line in enumerate(_read(root_tasks), 1):
        if line.startswith("## "):
            in_blockers = "blocker" in line.lower()
        if PHASE_ROW.match(line) and not in_blockers:
            cells = _cells(line)
            if len(cells) != 5:
                problems.append(f"tasks.md:{n}: phase row needs 5 cells, has {len(cells)}")
                continue
            pid, name, folder, status, exit_test = cells
            if status not in STATUSES:
                problems.append(f"tasks.md:{n}: {pid} has unknown status {status!r}")
            phases.append(Phase(pid, name, folder, status, exit_test))
        elif in_blockers and BLOCKER_ROW.match(line):
            cells = _cells(line)
            if len(cells) != 5:
                problems.append(f"tasks.md:{n}: blocker row needs 5 cells, has {len(cells)}")
                continue
            if cells[4] not in BLOCKER_STATUSES:
                problems.append(f"tasks.md:{n}: {cells[0]} has unknown status {cells[4]!r}")
            blockers.append(Blocker(*cells))

    seen: set[str] = set()
    for phase in phases:
        phase_dir = stage / phase.folder
        tasks_file = phase_dir / "tasks.md"
        if not tasks_file.exists():
            if phase.status in ("IN_PROGRESS", "IN_REVIEW", "VERIFIED"):
                problems.append(f"{phase.id} is {phase.status} but {tasks_file} does not exist")
            continue
        phase.planned = True
        group = ""
        for n, line in enumerate(_read(tasks_file), 1):
            heading = GROUP_HEADING.match(line)
            if heading:
                group = heading.group(1)
                phase.groups[group] = heading.group(2)
                continue
            if not TASK_ROW.match(line):
                continue
            where = f"{phase.folder}/tasks.md:{n}"
            cells = _cells(line)
            if len(cells) != 7:
                problems.append(f"{where}: task row needs 7 cells, has {len(cells)}")
                continue
            tid, title, owner, depends, status, review, evidence = cells
            if not tid.startswith(phase.id + "-"):
                problems.append(f"{where}: {tid} is listed under phase {phase.id}")
            if tid in seen:
                problems.append(f"{where}: duplicate task id {tid}")
            seen.add(tid)
            if status not in STATUSES:
                problems.append(f"{where}: {tid} has unknown status {status!r}")
            if status == "BLOCKED" and not evidence:
                problems.append(f"{where}: {tid} is BLOCKED but gives no reason in Evidence")
            if status == "VERIFIED" and not evidence:
                problems.append(f"{where}: {tid} is VERIFIED but records no evidence")
            deps = [d.strip() for d in depends.split(",") if d.strip() and d.strip() != "-"]
            if group and not tid.startswith(group + "."):
                problems.append(f"{where}: {tid} sits under heading {group}")
            phase.tasks.append(Task(tid, title, owner, deps, status, review, evidence, group))

        card_file = phase_dir / "phase.md"
        if card_file.exists():
            cards = {m.group(1) for line in _read(card_file) if (m := CARD_HEADING.match(line))}
            rows = {t.id for t in phase.tasks}
            for missing in sorted(cards - rows):
                problems.append(f"{phase.id}: card {missing} in phase.md has no row in tasks.md")
            for missing in sorted(rows - cards):
                problems.append(f"{phase.id}: row {missing} in tasks.md has no card in phase.md")

    known = {t.id for p in phases for t in p.tasks}
    for phase in phases:
        for task in phase.tasks:
            for dep in task.depends:
                if dep not in known:
                    problems.append(f"{task.id} depends on unknown task {dep}")
    problems.extend(_cycles(phases))
    return Tracker(phases, blockers, problems)


def _cycles(phases: list[Phase]) -> list[str]:
    graph = {t.id: t.depends for p in phases for t in p.tasks}
    state: dict[str, int] = {}
    found: list[str] = []

    def visit(node: str, path: list[str]) -> None:
        state[node] = 1
        for dep in graph.get(node, []):
            if state.get(dep) == 1:
                found.append("dependency cycle: " + " -> ".join([*path, node, dep]))
            elif dep in graph and state.get(dep) is None:
                visit(dep, [*path, node])
        state[node] = 2

    for node in graph:
        if state.get(node) is None:
            visit(node, [])
    return found


def next_tasks(tracker: Tracker) -> list[Task]:
    """Tasks that can start now: TODO, and every dependency VERIFIED."""
    done = {tid for tid, t in tracker.all_tasks().items() if t.status == "VERIFIED"}
    phase = tracker.active_phase()
    if phase is None:
        return []
    return [t for t in phase.tasks if t.status == "TODO" and all(d in done for d in t.depends)]


def _progress(phase: Phase) -> str:
    if not phase.tasks:
        return "not planned yet" if not phase.planned else "no tasks"
    verified = sum(t.status == "VERIFIED" for t in phase.tasks)
    return f"{verified}/{len(phase.tasks)} tasks verified"


def render_status(tracker: Tracker) -> str:
    out: list[str] = ["", "VetAI Stage: build flow", "=" * 23, ""]
    out.append("  " + "  ->  ".join(f"{p.id} {p.name}" for p in tracker.phases))
    out.append("")
    for phase in tracker.phases:
        out.append(f"  {MARK.get(phase.status, '[?]')} {phase.id} {phase.name:<30} {_progress(phase)}")
    active = tracker.active_phase()
    if active and active.tasks:
        out += ["", f"Active phase: {active.id} {active.name}", f"  Exit test: {active.exit_test}"]
        for group, name in active.groups.items():
            out.append(f"  {group} {name}")
            for task in (t for t in active.tasks if t.group == group):
                out.append(f"    {MARK.get(task.status, '[?]')} {task.id:<9} {task.title}")
    open_blockers = [b for b in tracker.blockers if b.status == "OPEN"]
    if open_blockers:
        out += ["", "Open blockers:"]
        out += [f"  {b.id:<7} needed by {b.needed_by:<3} owner {b.owner:<11} {b.text}" for b in open_blockers]
    in_flight = [
        t
        for t in tracker.all_tasks().values()
        if t.status in ("IN_PROGRESS", "IN_REVIEW", "CHANGES_REQUESTED")
    ]
    if in_flight:
        out += ["", "In flight:"] + [f"  {MARK[t.status]} {t.id:<9} {t.title}" for t in in_flight]
    ready = next_tasks(tracker)
    out += ["", "Next (ready to start):"]
    out += [f"  {t.id:<9} {t.title}" for t in ready] or ["  none: finish or unblock the tasks in flight"]
    out += [
        "",
        "Legend: [x] verified  [>] in progress  [?] in review  [~] changes requested  [!] blocked  [ ] to do",
    ]
    if tracker.problems:
        out += ["", f"Tracker problems ({len(tracker.problems)}): run python plot.py --check"]
    return "\n".join(out)


def render_product() -> str:
    out = ["", "Finished product: how one question is answered", ""]
    for n, (step, phase, refs) in enumerate(PRODUCT_FLOW, 1):
        out.append(f"  {n:>2}. {step:<78} built in {phase}  ({refs})")
    return "\n".join(out)


def _node(text: str) -> str:
    return text.replace('"', "'")


def render_mermaid(tracker: Tracker) -> str:
    classes = (
        "  classDef VERIFIED fill:#E8F5E9,stroke:#2E7D32,color:#1B5E20;\n"
        "  classDef IN_PROGRESS fill:#E3F2FD,stroke:#1565C0,color:#0D47A1;\n"
        "  classDef IN_REVIEW fill:#FFF8E1,stroke:#F9A825,color:#5D4037;\n"
        "  classDef CHANGES_REQUESTED fill:#FFF3E0,stroke:#EF6C00,color:#E65100;\n"
        "  classDef BLOCKED fill:#FFEBEE,stroke:#C62828,color:#B71C1C;\n"
        "  classDef TODO fill:#F5F5F5,stroke:#9E9E9E,color:#424242;\n"
    )
    parts = [
        "# Flow diagrams",
        "",
        "Generated by `python plot.py --diagram` from the trackers. Do not edit by hand.",
        "Colours: green verified, blue in progress, yellow in review, orange changes requested, "
        "red blocked, grey to do.",
        "",
        "## 1. Build flow (phases and blockers)",
        "",
        "```mermaid",
        "flowchart LR",
        classes.rstrip("\n"),
    ]
    for phase in tracker.phases:
        parts.append(
            f'  {phase.id}["{phase.id} {_node(phase.name)}<br/>{_node(_progress(phase))}"]:::{phase.status}'
        )
    for a, b in zip(tracker.phases, tracker.phases[1:], strict=False):
        parts.append(f"  {a.id} --> {b.id}")
    for blocker in (b for b in tracker.blockers if b.status == "OPEN"):
        label = _node(blocker.text.split(":")[0].split("(")[0][:48].strip())
        parts.append(f'  {blocker.id.replace("-", "_")}(["{blocker.id}: {label}"]):::BLOCKED')
        if any(p.id == blocker.needed_by for p in tracker.phases):
            parts.append(f"  {blocker.id.replace('-', '_')} -.-> {blocker.needed_by}")
    parts += ["```", ""]

    active = tracker.active_phase()
    if active and active.tasks:
        parts += [
            f"## 2. Active phase: {active.id} {active.name} (tasks and dependencies)",
            "",
            "```mermaid",
            "flowchart TD",
            classes.rstrip("\n"),
        ]
        for group, name in active.groups.items():
            parts.append(f'  subgraph {group.replace("-", "_")}["{group} {_node(name)}"]')
            for task in (t for t in active.tasks if t.group == group):
                nid = task.id.replace("-", "_").replace(".", "_")
                parts.append(f'    {nid}["{task.id}<br/>{_node(task.title[:44])}"]:::{task.status}')
            parts.append("  end")
        for task in active.tasks:
            for dep in task.depends:
                parts.append(
                    f"  {dep.replace('-', '_').replace('.', '_')} --> "
                    f"{task.id.replace('-', '_').replace('.', '_')}"
                )
        parts += ["```", ""]

    parts += [
        "## 3. Finished product: how one question is answered",
        "",
        "Each box names the phase that builds it.",
        "",
        "```mermaid",
        "flowchart TD",
    ]
    parts += [
        '  Q["Vet question"] --> G["Login and audit · P5"] --> S{"In scope? · P4"}',
        '  S -- no --> OOS["out_of_scope"]',
        '  S -- yes --> SP{"Species clear? · P4"}',
        '  SP -- no --> CL["needs_clarification"]',
        '  SP -- yes --> M["Map codes, split question · P4"] --> R["DAT root · P4"]',
        '  R --> C1["Reasoning"] & C2["Literature"] & C3["Ontology"] & C4["Pharmacology"] '
        '& C5["Internal medicine"] & C6["Provenance"]',
        '  C1 & C2 & C3 & C4 & C5 & C6 --> SY["Synthesis, conflicts · P4"] --> V{"Verifier gate · P1"}',
        '  V -- nothing survives --> NE["no_evidence answer"]',
        '  V -- unavailable --> FC["blocked: fail closed"]',
        '  V -- verified --> SF["Safety · P1"] --> W["Local model writes · P3"] --> RC["Re-check text · P1"]',
        '  RC --> A["Cited answer, confidence, flags"] --> SOAP["SOAP: draft, vet review, save · P5"]',
        "```",
        "",
        "Retrieval children (C1 to C6) are built in P2 (knowledge) and wired into the tree in P4.",
        "",
    ]
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--product", action="store_true", help="show the product question flow")
    mode.add_argument("--diagram", action="store_true", help="rewrite docs/FLOW.md")
    mode.add_argument("--check", action="store_true", help="validate trackers; exit 1 on problems")
    parser.add_argument("--stage", type=Path, default=STAGE, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    tracker = load(args.stage)

    if args.check:
        if tracker.problems:
            print(f"{len(tracker.problems)} tracker problem(s):")
            print("\n".join(f"  - {p}" for p in tracker.problems))
            return 1
        print(
            f"Trackers OK: {len(tracker.phases)} phases, {len(tracker.all_tasks())} tasks, "
            f"{len(tracker.blockers)} blockers."
        )
        return 0
    if args.diagram:
        target = args.stage / "docs" / "FLOW.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_mermaid(tracker), encoding="utf-8", newline="\n")
        print(f"Wrote {target}")
        return 1 if tracker.problems else 0
    if args.product:
        print(render_product())
        return 0
    print(render_status(tracker))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
