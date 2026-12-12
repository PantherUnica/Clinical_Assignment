"""Save the top 6 passages for every development question, once, so every model reads the same (P3-T03.1).

python scripts/freeze_dev_passages.py

Written outside git, as it holds book text. Refuses to overwrite: delete the folder by hand to freeze again.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from vetai.config import Database, DbRole, get_settings, local_root
from vetai.db import connect
from vetai.evaluation.questions import load_page_questions, load_questions
from vetai.graph import find
from vetai.models.embedding import Embedder

OUT = local_root() / "evals" / "p3_dev" / "passages.jsonl"


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    questions: list[dict[str, Any]] = [
        {"id": f"dev-p{n:03d}", "question": q, "required_books": sorted({b for b, _ in pages})}
        for n, (q, pages) in enumerate(load_page_questions(), start=1)
    ]
    questions += [
        {"id": q["id"], "question": q["question"], "required_books": q["required_books"]}
        for q in load_questions("dev")
    ]
    embedder = Embedder()
    rows = []
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        for q in questions:
            found = find(conn, q["question"], embedder.question(q["question"]))
            # what the vet would see; the chapter is never shown, so the model does not see it either
            q["passages"] = [
                {
                    "passage_id": f.passage_id,
                    "book_id": f.source_id,
                    "section": f.section,
                    "body": f.body,
                    "page_start": f.page_start,
                    "page_end": f.page_end,
                }
                for f in found.passages
            ]
            rows.append(json.dumps(q, ensure_ascii=False, sort_keys=True))
    data = ("\n".join(rows) + "\n").encode("utf-8")
    with OUT.open("xb") as f:  # never overwrite a frozen set
        f.write(data)
    print(f"{len(rows)} questions frozen; sha256 {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
