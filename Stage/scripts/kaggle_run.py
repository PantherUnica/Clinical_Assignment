"""The bake-off on Kaggle's free GPU (P3-T02.2, P3-D2). The laptop only uploads, starts and scores.

python scripts/kaggle_run.py upload                  private dataset: the prompts for the frozen dev passages
python scripts/kaggle_run.py push  <hf-model-id>     a private notebook that answers every prompt
python scripts/kaggle_run.py fetch <hf-model-id>     its answers, read and verified here; counts only

Kaggle's token is read from `.env` (KAGGLE_USERNAME, and KAGGLE_API_TOKEN or the older KAGGLE_KEY) and passed
to the kaggle tool only. It is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from statistics import mean
from typing import Any

from vetai.config import STAGE_DIR, env_file_path, local_root
from vetai.contracts.verification import Passage
from vetai.generation import PROMPT_VERSION, MalformedReplyError, build_prompt, read_reply
from vetai.verify import verify_claims

FROZEN = local_root() / "evals" / "p3_dev" / "passages.jsonl"
WORK = local_root() / "kaggle"
DATASET = "vetai-p3-dev"
KAGGLE = Path(sys.executable).parent / "kaggle.exe"


def _from_env_file() -> dict[str, str]:
    """Only the Kaggle lines of `.env`; nothing else in it is read into this process."""
    found = {}
    files = [f for f in (STAGE_DIR.parent / ".env", env_file_path()) if f.exists()]  # the latter wins
    for line in (line for f in files for line in f.read_text(encoding="utf-8").splitlines()):
        name, _, value = line.removeprefix("export ").partition("=")
        if name.strip() in ("KAGGLE_USERNAME", "KAGGLE_API_TOKEN", "KAGGLE_KEY"):
            found[name.strip()] = value.strip().strip('"')
    return found


def kaggle(*args: str) -> None:
    found = _from_env_file()
    if "KAGGLE_API_TOKEN" not in found and "KAGGLE_KEY" not in found:
        raise SystemExit("KAGGLE_API_TOKEN is not in .env (KG-1)")
    subprocess.run([str(KAGGLE), *args], env={**os.environ, **found}, check=True)


def user() -> str:
    if name := _from_env_file().get("KAGGLE_USERNAME"):
        return name
    raise SystemExit("KAGGLE_USERNAME is not in .env (KG-1)")


def frozen() -> list[dict[str, Any]]:
    return [json.loads(line) for line in FROZEN.read_text(encoding="utf-8").splitlines()]


def passages(row: dict[str, Any]) -> list[Passage]:
    return [Passage(source_id=p["passage_id"], text=p["body"], section=p["section"]) for p in row["passages"]]


def slug(model: str) -> str:
    return "vetai-" + re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def upload() -> None:
    folder = WORK / DATASET
    folder.mkdir(parents=True, exist_ok=True)
    rows = [
        json.dumps({"id": r["id"], "messages": build_prompt(r["question"], None, passages(r))})
        for r in frozen()
    ]
    (folder / "prompts.jsonl").write_text("\n".join(rows) + "\n", encoding="utf-8")
    meta = {"title": DATASET, "id": f"{user()}/{DATASET}", "licenses": [{"name": "other"}]}
    (folder / "dataset-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    kaggle("datasets", "create", "-p", str(folder), "-q")  # private unless --public, which is never passed


def push(model: str) -> None:
    folder = WORK / slug(model)
    folder.mkdir(parents=True, exist_ok=True)
    code = (STAGE_DIR / "training" / "kaggle" / "answer.py").read_text(encoding="utf-8")
    (folder / "answer.py").write_text(
        code.replace("__MODEL__", model).replace("__DATASET__", DATASET), encoding="utf-8"
    )
    meta = {
        "id": f"{user()}/{slug(model)}",
        "title": slug(model),
        "code_file": "answer.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,  # to fetch the model from its maker's page
        "dataset_sources": [f"{user()}/{DATASET}"],
    }
    (folder / "kernel-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    kaggle("kernels", "push", "-p", str(folder), "--accelerator", "NvidiaTeslaT4")


def score(answers: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts only: the replies quote the books, so they stay on the laptop."""
    rows = {r["id"]: r for r in frozen()}
    malformed = no_answer = claims = kept = answered = 0
    for a in answers:
        row = rows[a["id"]]
        given = passages(row)
        try:
            reply = read_reply(a["raw"], given, None)
        except MalformedReplyError:
            malformed += 1
            continue
        no_answer += not reply.answerable
        verdicts = verify_claims(reply.claims, given).verdicts
        claims += len(verdicts)
        good = [v for v in verdicts if v.verified]
        kept += len(good)
        books = {s.split(":")[0] for v in good for s in [v.source_id or ""]}
        answered += bool(books & set(row["required_books"]))
    return {
        "prompt_version": PROMPT_VERSION,
        "questions": len(answers),
        "answered_from_a_required_book": answered,
        "claims": claims,
        "claims_verified": kept,
        "said_no_answer": no_answer,
        "malformed_replies": malformed,
        "mean_seconds": round(mean(a["seconds"] for a in answers), 1) if answers else None,
    }


def fetch(model: str) -> None:
    folder = WORK / slug(model) / "output"
    folder.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", f"{user()}/{slug(model)}", "-p", str(folder), "-o")
    answers = [
        json.loads(line) for line in (folder / "answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    result = {
        "model": model,
        **json.loads((folder / "meta.json").read_text(encoding="utf-8")),
        **score(answers),
    }
    print(json.dumps(result, indent=1))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["upload", "push", "fetch"])
    parser.add_argument("model", nargs="?")
    args = parser.parse_args()
    if args.step == "upload":
        upload()
    elif not args.model:
        parser.error("a Hugging Face model id is needed")
    elif args.step == "push":
        push(args.model)
    else:
        fetch(args.model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
