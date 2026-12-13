"""Ask Gemma the PoC's 200 single-book questions and write what a vet would be shown (the user, 2026-12-13).

    python scripts/poc_practice.py upload   search each question, send the prompts as a private dataset
    python scripts/poc_practice.py push     run Gemma on them in a private Kaggle notebook
    python scripts/poc_practice.py report   score through the real answer pipeline; write the answers file

Practice only: these questions are spent as a test (`evals/datasets/seen_questions.json`) and never go into
training. The answers file quotes the books, so it is written outside git, under %LOCALAPPDATA%\\vetai.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import astuple
from typing import Any

from kaggle_run import asked_species
from vetai import chat
from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.config import Database, DbRole, get_settings, local_root
from vetai.contracts import QueryRequest
from vetai.contracts.verification import Passage
from vetai.db import connect
from vetai.generation import PROMPT_VERSION, build_prompt
from vetai.graph import find
from vetai.kaggle import WORK, output, push, put_dataset
from vetai.knowledge.corpus import POC
from vetai.models.embedding import Embedder
from vetai.pipeline import answer_query
from vetai.retrieval.fulltext import Found

DATASET = "vetai-poc-practice"
KERNEL = "vetai-poc-practice-gemma"
BOOKS = {"bw": "Blackwells_5min_consult_100_QA.md", "bsava": "BSAVA_formulary_100_QA.md"}
FOUND = WORK / DATASET / "found.jsonl"  # the passages each prompt was built from, kept for scoring
OUT = local_root() / "reports" / "poc_practice_gemma.md"
_ITEM = re.compile(r"^\*\*(\d+)\. (.+?)\*\*\s*\n_\[(.+?)\]_\s*\n(.+?)(?=\n\n|\Z)", re.MULTILINE | re.DOTALL)


def questions() -> list[dict[str, str]]:
    rows = []
    for prefix, name in BOOKS.items():
        text = (POC / "reports" / "PoC_run1" / name).read_text(encoding="utf-8")
        for m in _ITEM.finditer(text):
            rows.append(
                {"id": f"{prefix}-{int(m[1]):03d}", "question": m[2], "topic": m[3], "poc": m[4].strip()}
            )
    return rows


def upload() -> None:
    embedder, prompts, kept = Embedder(), [], []
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        for q in questions():
            species = asked_species(q["question"])
            found = find(conn, q["question"], embedder.question(q["question"]), species=species).passages
            passages = [Passage(source_id=f.passage_id, text=f.body, section=f.section) for f in found]
            prompts.append(
                json.dumps({"id": q["id"], "messages": build_prompt(q["question"], species, passages)})
            )
            kept.append(json.dumps({"id": q["id"], "found": [astuple(f) for f in found]}))
    FOUND.parent.mkdir(parents=True, exist_ok=True)
    FOUND.write_text("\n".join(kept) + "\n", encoding="utf-8")
    put_dataset(DATASET, prompts, f"PoC practice, prompt v{PROMPT_VERSION}")
    print(f"{len(prompts)} prompts sent")


def answer(q: dict[str, str], found: list[Found], raw: str) -> dict[str, Any]:
    """The same path as the chat page, with the search and Kaggle replaced by what was saved."""
    species = asked_species(q["question"])
    request = QueryRequest(question=q["question"], species=species)
    draft = chat.draft_source(lambda _q, _s: found, lambda _messages: raw, chat.titles())
    return answer_query(request, MemoryAuditSink(BUNDLE), draft_source=draft).model_dump(mode="json")


def report() -> None:
    folder = output(KERNEL)
    raw = {
        r["id"]: r["raw"] for r in map(json.loads, (folder / "answers.jsonl").read_text("utf-8").splitlines())
    }
    found = {
        r["id"]: [Found(*f) for f in r["found"]]
        for r in map(json.loads, FOUND.read_text(encoding="utf-8").splitlines())
    }
    kinds: Counter[str] = Counter()
    parts = []
    for q in questions():
        res = answer(q, found[q["id"]], raw.get(q["id"], ""))
        kinds[res["kind"]] += 1
        parts.append(_markdown(q, res))
    head = [
        "# Gemma 4 E4B on the PoC's 200 practice questions",
        "",
        f"Prompt v{PROMPT_VERSION}. Each answer went through the real pipeline: search, Gemma on Kaggle, the",
        "verifier and the show rules. Only verified claims are shown, each with its book and page.",
        "**Internal: quotes the books. Do not commit or share outside the team.**",
        "",
        "| Outcome | Questions |",
        "| --- | ---: |",
        *(f"| {k} | {n} |" for k, n in sorted(kinds.items())),
        "",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(head + parts), encoding="utf-8")
    print(dict(kinds), "->", OUT)


def _markdown(q: dict[str, str], res: dict[str, Any]) -> str:
    species = asked_species(q["question"])
    lines = [
        f"## {q['id']}. {q['question']}",
        "",
        f"Species used: {species.value if species else 'not given'}",
        "",
    ]
    if res["kind"] == "answer":
        lines += ["**Gemma (verified):**", "", res["answer"], ""]
        for n, c in enumerate(res["citations"], start=1):
            section = f", {c['section']}" if c.get("section") else ""
            lines.append(f"[{n}] {c['title']}{section}, PDF p. {c['pdf_page_start']}")
    else:
        lines.append(f"**Gemma:** nothing shown ({res['kind']}). {res.get('message', '')}".rstrip())
    lines += ["", f"**PoC answer ({q['topic']}):** {q['poc']}", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["upload", "push", "report"])
    step = parser.parse_args().step
    if step == "upload":
        upload()
    elif step == "push":
        push(chat.MODEL, DATASET, KERNEL)
    else:
        report()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
