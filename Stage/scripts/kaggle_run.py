"""The bake-off on Kaggle's free GPU (P3-T02.2, P3-D2). The laptop only uploads, starts and scores.

python scripts/kaggle_run.py upload                  private dataset: the prompts for the frozen dev passages
python scripts/kaggle_run.py push  <hf-model-id>     a private notebook that answers every prompt
python scripts/kaggle_run.py fetch <hf-model-id>     its answers, read and verified here; counts only

The Kaggle calls themselves are in `vetai.kaggle`.
"""

from __future__ import annotations

import argparse
import json
from statistics import mean
from typing import Any

from vetai.config import local_root
from vetai.contracts import Species
from vetai.contracts.verification import Passage
from vetai.generation import PROMPT_VERSION, MalformedReplyError, build_prompt, read_reply
from vetai.kaggle import output, push, put_dataset, slug
from vetai.text import match_key, normalise
from vetai.text.clinical import species_mentions
from vetai.verify import verify_claims
from vetai.verify.excerpt import book_words
from vetai.verify.prepare import prepare

FROZEN = local_root() / "evals" / "p3_dev" / "passages.jsonl"
DATASET = "vetai-p3-dev"


def frozen() -> list[dict[str, Any]]:
    return [json.loads(line) for line in FROZEN.read_text(encoding="utf-8").splitlines()]


def passages(row: dict[str, Any]) -> list[Passage]:
    return [Passage(source_id=p["passage_id"], text=p["body"], section=p["section"]) for p in row["passages"]]


def asked_species(question: str) -> Species | None:
    """The one animal the question names; none when it names none or several (a vet always gives one)."""
    named = {m.species for m in species_mentions(match_key(normalise(question).text))}
    return Species(named.pop()) if len(named) == 1 else None


def upload() -> None:
    rows = [
        json.dumps({"id": r["id"], "messages": build_prompt(q, asked_species(q), passages(r))})
        for r in frozen()
        for q in [r["question"]]
    ]
    put_dataset(DATASET, rows, f"prompt v{PROMPT_VERSION}")


def score(answers: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts only: the replies quote the books, so they stay on the laptop."""
    rows = {r["id"]: r for r in frozen()}
    malformed = no_answer = claims = kept = answered = 0
    for a in answers:
        row = rows[a["id"]]
        given = passages(row)
        species = asked_species(row["question"])
        try:
            reply = read_reply(a["raw"], given, species)
        except MalformedReplyError:
            malformed += 1
            continue
        no_answer += not reply.answerable
        verdicts = verify_claims(reply.claims, given).verdicts
        claims += len(verdicts)
        by_id = {p.source_id: p for p in given}
        good = [  # what the vet would be shown: verified, and passing the show rules (verifier 2.4.0)
            v
            for c, v in zip(reply.claims, verdicts, strict=True)
            if v.verified and book_words(prepare(by_id[v.source_id or ""]), c, species).reason is None
        ]
        kept += len(good)
        books = {s.split(":")[0] for v in good for s in [v.source_id or ""]}
        answered += bool(books & set(row["required_books"]))
    return {
        "questions": len(answers),
        "answered_from_a_required_book": answered,
        "claims": claims,
        "claims_verified": kept,
        "said_no_answer": no_answer,
        "malformed_replies": malformed,
        "mean_seconds": round(mean(a["seconds"] for a in answers), 1) if answers else None,
    }


def fetch(model: str) -> None:
    folder = output(slug(model))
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
        push(args.model, DATASET, slug(args.model))
    else:
        fetch(args.model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
