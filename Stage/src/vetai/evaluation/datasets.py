"""Versioned evaluation datasets (P1-T01.2, P1-T02).

Every dataset has a committed manifest in `evals/datasets/`, with the SHA-256 of each of its files. A
file that is missing or has changed by one byte is an error. Rows made from books stay outside the repo,
in `%LOCALAPPDATA%\\vetai\\evals\\`. The held-out split is refused unless the caller passes `gate=True`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from vetai.config import STAGE_DIR, local_root
from vetai.contracts import Claim
from vetai.contracts.common import Strict
from vetai.contracts.verification import Passage, RejectReason

MANIFEST_DIR = STAGE_DIR / "evals" / "datasets"
SEEN_QUESTIONS = MANIFEST_DIR / "seen_questions.json"


class DatasetError(Exception):
    """A dataset file is missing, changed or malformed."""


class HeldOutError(DatasetError):
    """The held-out split was asked for outside a gate run."""


class DataFile(Strict):
    path: str = Field(min_length=1, description="Relative to the dataset's root, with forward slashes")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: int = Field(ge=0)


class Manifest(Strict):
    name: str = Field(pattern=r"^[a-z0-9_]+$")
    version: int = Field(ge=1)
    split: Literal["dev", "held_out", "safety"]
    location: Literal["repo", "local"] = Field(description="local: book-derived, never committed")
    cases: DataFile
    passages: DataFile
    origin: str = Field(min_length=1)
    licence: str = Field(min_length=1)
    created: date

    @property
    def files(self) -> tuple[DataFile, DataFile]:
        return self.cases, self.passages

    @property
    def root(self) -> Path:
        return STAGE_DIR / "evals" if self.location == "repo" else local_root() / "evals"


class Case(Strict):
    """One labelled claim."""

    id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    expected: Literal["accept", "reject"]
    reasons: list[RejectReason] = Field(default_factory=list)
    claim: Claim
    question_id: str | None = None
    group: str | None = Field(default=None, description="Book and chapter group the split was made on")

    @property
    def labelled_claim(self) -> Claim:
        """The claim, with the case ID as its claim ID."""
        return self.claim.model_copy(update={"claim_id": self.id})


@dataclass(frozen=True)
class ClaimSet:
    manifest: Manifest
    cases: list[Case]
    passages: dict[str, Passage]


def describe_file(path: Path, root: Path) -> DataFile:
    """The manifest entry of a JSON Lines file."""
    data = path.read_bytes()
    return DataFile(
        path=path.relative_to(root).as_posix(),
        sha256=hashlib.sha256(data).hexdigest(),
        rows=sum(1 for line in data.splitlines() if line.strip()),
    )


def load_manifest(name: str, folder: Path = MANIFEST_DIR) -> Manifest:
    path = folder / f"{name}.json"
    if not path.is_file():
        raise DatasetError(f"no manifest {path}")
    return Manifest.model_validate_json(path.read_text(encoding="utf-8"))


def check_files(manifest: Manifest, root: Path | None = None) -> list[str]:
    """Every problem with the dataset's files; empty means they are exactly what the manifest says."""
    base = root or manifest.root
    problems = []
    for file in manifest.files:
        path = base / file.path
        if not path.is_file():
            problems.append(f"{manifest.name}: {file.path} is missing")
        elif describe_file(path, base) != file:
            problems.append(f"{manifest.name}: {file.path} is not the file the manifest describes")
    return problems


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_claim_set(manifest: Manifest, *, gate: bool = False, root: Path | None = None) -> ClaimSet:
    """Load a claim set after checking its hashes. The held-out split needs `gate=True`."""
    if manifest.split == "held_out" and not gate:
        raise HeldOutError(f"{manifest.name} is held out; it is read only in a gate run (--gate)")
    problems = check_files(manifest, root)
    if problems:
        raise DatasetError("; ".join(problems))
    base = root or manifest.root
    passages = [Passage.model_validate(row) for row in _rows(base / manifest.passages.path)]
    return ClaimSet(
        manifest=manifest,
        cases=[Case.model_validate(row) for row in _rows(base / manifest.cases.path)],
        passages={p.source_id: p for p in passages},
    )


# ---------------------------------------------------------------- leakage (P1-T02.3)


def question_hash(text: str) -> str:
    """A fingerprint that ignores case, spacing and punctuation, so a re-typed question still matches."""
    plain = "".join(ch for ch in text.lower() if ch.isalnum())
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def seen_overlap(
    question_ids: Iterable[str] = (), questions: Iterable[str] = (), path: Path = SEEN_QUESTIONS
) -> list[str]:
    """IDs of already-seen PoC questions found among these IDs or question texts."""
    seen: dict[str, str | None] = json.loads(path.read_text(encoding="utf-8"))["questions"]
    by_hash = {digest: qid for qid, digest in seen.items() if digest}
    found = {qid for qid in question_ids if qid in seen}
    found |= {by_hash[h] for h in map(question_hash, questions) if h in by_hash}
    return sorted(found)
