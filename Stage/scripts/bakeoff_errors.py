"""Why bake-off answers were lost (P3-T04.1). Counts, field names and ids only; no book text.

python scripts/bakeoff_errors.py <hf-model-id> [...]
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from typing import Any

from kaggle_run import asked_species, frozen, passages
from vetai.generation import MalformedReplyError, read_reply
from vetai.kaggle import WORK, slug
from vetai.verify import verify_claims


def shape(raw: str) -> str:
    """The JSON keys the model used, for a reply with the wrong fields."""
    text = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        body = json.loads(text)
    except json.JSONDecodeError:
        return "not JSON"
    if not isinstance(body, dict):
        return type(body).__name__
    claims = body.get("claims")
    inner = sorted(claims[0]) if isinstance(claims, list) and claims and isinstance(claims[0], dict) else []
    return f"top={sorted(body)} claim={inner}"


def groups(answers: list[dict[str, Any]]) -> dict[str, Any]:
    rows = {r["id"]: r for r in frozen()}
    broken: Counter[str] = Counter()
    shapes: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    refused_with_book = 0
    for a in answers:
        row = rows[a["id"]]
        given = passages(row)
        try:
            reply = read_reply(a["raw"], given, asked_species(row["question"]))
        except MalformedReplyError as exc:
            broken[str(exc)] += 1
            if "fields" in str(exc):
                shapes[shape(a["raw"])] += 1
            continue
        books = {p["passage_id"].split(":")[0] for p in row["passages"]}
        refused_with_book += not reply.answerable and bool(books & set(row["required_books"]))
        for v in verify_claims(reply.claims, given).verdicts:
            reasons.update(r.value for r in v.reasons)
    return {
        "broken_replies": dict(broken.most_common()),
        "wrong_field_shapes": dict(shapes.most_common(6)),
        "claim_reject_reasons": dict(reasons.most_common()),
        "refused_though_a_required_book_was_given": refused_with_book,
    }


def main() -> int:
    for model in sys.argv[1:]:
        out = WORK / slug(model) / "output" / "answers.jsonl"
        answers = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
        print(model, json.dumps(groups(answers), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
