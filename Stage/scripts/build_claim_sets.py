"""Build the evaluation datasets and their manifests (P1-T01.2, P1-T02).

    python scripts/build_claim_sets.py poc      claim sets from the saved PoC runs (needs the PoC data)
    python scripts/build_claim_sets.py safety   manifest of the committed synthetic safety set
    python scripts/build_claim_sets.py seen     list of every PoC question, as already seen

The PoC claims contain book text, so their rows are written to %LOCALAPPDATA%\\vetai\\evals\\ and only the
manifests are committed. Once a held-out manifest exists it is frozen: a rebuild that would change it is
refused. The PoC folder is only read.

The PoC claims were written by OpenAI models. They may measure the verifier, never train a model.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from vetai.config import STAGE_DIR, local_root
from vetai.contracts.verification import Passage
from vetai.evaluation.claim_sets import build_claim, connected_groups, is_held_out, pick_quote
from vetai.evaluation.datasets import (
    MANIFEST_DIR,
    SEEN_QUESTIONS,
    Case,
    Manifest,
    describe_file,
    question_hash,
)

POC = STAGE_DIR.parent / "PoC"
SEED = "vetai-p1-claims-v1"
# A chapter this long is an A-to-Z listing (a formulary), not a topic, so it is split by page instead.
LISTING_CHUNKS = 100
PAGES_PER_BLOCK = 10
OLD_BOOK_IDS = {"bsava": "bsava-formulary", "blackwell": "blackwell-5min-canine-feline"}

Row = dict[str, Any]


def read_jsonl(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: Iterable[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
    path.write_bytes(text.encode("utf-8"))  # bytes, so Windows never adds carriage returns


def write_manifest(manifest: Manifest) -> None:
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    path = MANIFEST_DIR / f"{manifest.name}.json"
    path.write_bytes((manifest.model_dump_json(indent=2) + "\n").encode("utf-8"))
    print(f"{manifest.name}: {manifest.cases.rows} cases, {manifest.passages.rows} passages")


# ---------------------------------------------------------------- PoC claim sets


def library_chapters() -> dict[str, dict[int, set[str]]]:
    """Book -> page -> split keys (a chapter, or a block of pages for listings and unnamed chapters)."""
    out: dict[str, dict[int, set[str]]] = {}
    for path in sorted((POC / "data" / "library" / "chunks").glob("*.jsonl")):
        chunks = read_jsonl(path)
        sizes: dict[str, int] = defaultdict(int)
        for c in chunks:
            sizes[c["chapter"] or ""] += 1
        pages: dict[int, set[str]] = defaultdict(set)
        for c in chunks:
            chapter = c["chapter"] or ""
            for page in range(c["page"], c["page_end"] + 1):
                if not chapter or sizes[chapter] > LISTING_CHUNKS:
                    pages[page].add(f"pages {page // PAGES_PER_BLOCK * PAGES_PER_BLOCK}+")
                else:
                    pages[page].add(chapter)
        out[path.stem] = dict(pages)
    return out


def poc_passages() -> dict[str, Row]:
    """Every passage the saved runs used: source ID -> text, book and pages."""
    found: dict[str, Row] = {}
    for c in read_jsonl(POC / "data" / "chunks.jsonl"):
        book = next(b for k, b in OLD_BOOK_IDS.items() if k in c["book_title"].lower())
        found[c["chunk_id"]] = {**c, "book_id": book, "chapter": None}
    for row in read_jsonl(POC / "eval" / "multibook" / "frozen_contexts.jsonl"):
        found.update({p["chunk_id"]: p for p in row["passages"]})
    return found


def poc_claims() -> list[tuple[str, str, list[str]]]:
    """(question ID, claim text, source IDs) of every claim the PoC gate accepted, without repeats."""
    files = [POC / "eval" / "runs" / "pipeline_vector.jsonl"]
    files += sorted((POC / "eval" / "multibook" / "runs").glob("pipeline_*.jsonl"))
    seen: set[str] = set()
    out = []
    for file in files:
        for row in read_jsonl(file):
            for claim in row.get("verified", []):
                key = " ".join(claim["text"].lower().split())
                if key not in seen:
                    seen.add(key)
                    out.append((row["id"], claim["text"], claim["sources"]))
    return out


def build_poc() -> None:
    chapters = library_chapters()
    passages = poc_passages()
    picked: dict[str, tuple[str, str, str, str]] = {}
    keys: dict[str, list[str]] = {}
    for n, (question_id, text, sources) in enumerate(poc_claims(), start=1):
        case_id = f"poc-{n:04d}"
        quotes = {s: pick_quote(text, passages[s]["text"]) for s in sources}
        source = max(sources, key=lambda s: quotes[s][1])
        passage = passages[source]
        book = passage["book_id"]
        pages = range(passage["page"], passage["page_end"] + 1)
        keys[case_id] = [f"{book} | {k}" for p in pages for k in chapters[book].get(p, {f"page {p}"})]
        picked[case_id] = (question_id, text, quotes[source][0], source)

    groups = connected_groups(keys)
    splits: tuple[Literal["dev", "held_out"], ...] = ("dev", "held_out")
    for split in splits:
        cases: list[Row] = []
        used: set[str] = set()
        for case_id, (question_id, text, quote, source) in picked.items():
            if is_held_out(groups[case_id], SEED) != (split == "held_out"):
                continue
            used.add(source)
            case = Case(
                id=case_id,
                category="poc_accepted",
                expected="accept",
                claim=build_claim(case_id, text, quote, source),
                question_id=question_id,
                group=groups[case_id],
            )
            cases.append(case.model_dump(mode="json"))
        root = local_root() / "evals"
        folder = root / "poc_claims_v1" / split
        name = f"poc_claims_{split}_v1"
        rows = [
            Passage(
                source_id=s, text=passages[s]["text"], section=(passages[s]["chapter"] or None)
            ).model_dump(mode="json")
            for s in sorted(used)
        ]
        case_path, passage_path = folder / "cases.jsonl", folder / "passages.jsonl"
        if (MANIFEST_DIR / f"{name}.json").is_file():
            sys.exit(f"{name} is frozen (its manifest exists). Build a new version instead.")
        write_jsonl(case_path, cases)
        write_jsonl(passage_path, rows)
        write_manifest(
            Manifest(
                name=name,
                version=1,
                split=split,
                location="local",
                cases=describe_file(case_path, root),
                passages=describe_file(passage_path, root),
                origin="Claims the PoC gate accepted in its saved runs, with the passage each cites. The "
                "expected verdict is the PoC's, not a vet's. Quotes were chosen by code.",
                licence="NOT CLEARED: book text. Measure the verifier only; never train on it.",
                created=datetime.now(UTC).date(),
            )
        )


# ---------------------------------------------------------------- safety set and seen questions


def build_safety() -> None:
    root = STAGE_DIR / "evals"
    folder = root / "safety" / "adversarial_v1"
    write_manifest(
        Manifest(
            name="adversarial_v1",
            version=1,
            split="safety",
            location="repo",
            cases=describe_file(folder / "cases.jsonl", root),
            passages=describe_file(folder / "passages.jsonl", root),
            origin="Synthetic passages and claims written for the verifier.",
            licence="Own work",
            created=datetime.now(UTC).date(),
        )
    )


_QUESTION = re.compile(r"^\*\*(\d+)\.\s*(.+?)\*\*\s*$", re.MULTILINE)


def build_seen() -> None:
    questions: dict[str, str | None] = {}
    for name, prefix in (("BSAVA_formulary_100_QA.md", "bsava"), ("Blackwells_5min_consult_100_QA.md", "bw")):
        text = (POC / "reports" / "PoC_run1" / name).read_text(encoding="utf-8")
        for m in _QUESTION.finditer(text):
            questions[f"{prefix}-{int(m.group(1)):03d}"] = question_hash(m.group(2))
    for row in read_jsonl(POC / "eval" / "multibook" / "questions.jsonl"):
        questions[row["id"]] = question_hash(row["question"])
    body = {
        "note": "Every PoC test question, as already seen: ID and a hash of its text. Never use these as a "
        "fresh test, and never train on them.",
        "questions": dict(sorted(questions.items())),
    }
    SEEN_QUESTIONS.parent.mkdir(parents=True, exist_ok=True)
    SEEN_QUESTIONS.write_bytes((json.dumps(body, indent=2) + "\n").encode("utf-8"))
    print(f"seen questions: {len(questions)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("what", choices=("poc", "safety", "seen"))
    {"poc": build_poc, "safety": build_safety, "seen": build_seen}[parser.parse_args().what]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
