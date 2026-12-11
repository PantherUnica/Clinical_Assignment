"""Measure retrieval on the development questions (P2-T04). Prints IDs and rates, never book text.

python scripts/eval_retrieval.py
"""

from __future__ import annotations

import json
import time

from vetai.config import Database, DbRole, get_settings
from vetai.db import connect
from vetai.evaluation.questions import QUESTIONS, load_questions, required_book_recall
from vetai.retrieval import search

TOP = 6


def mean(values: list[float]) -> str:
    return f"{100 * sum(values) / len(values):.0f}%"


def main() -> int:
    questions = load_questions("dev")
    poc_file = QUESTIONS.parent / "runs" / "retrieval_dev_cap2.jsonl"
    poc_rows = {r["id"]: r for r in map(json.loads, poc_file.read_text(encoding="utf-8").splitlines())}
    poc, every, shown, facts, seconds = [], [], [], [], []
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        print(f"{'question':<10}{'needs':>6}{'PoC':>7}{'ours':>7}{'shown':>7}  missing (ours)")
        for q in questions:
            need = q["required_books"]
            theirs = [p["book_id"] for p in poc_rows[q["id"]]["retrieved"][:TOP]]
            started = time.perf_counter()
            ours = search(conn, q["question"], limit=TOP, showable_only=False)
            seconds.append(time.perf_counter() - started)
            only = search(conn, q["question"], limit=TOP)
            poc.append(required_book_recall(need, theirs))
            every.append(required_book_recall(need, [p.source_id for p in ours]))
            shown.append(required_book_recall(need, [p.source_id for p in only]))
            for f in q["key_facts"]:
                facts.append(
                    float(
                        any(
                            p.source_id == f["book_id"] and p.page_start <= f["pdf_page"] <= p.page_end
                            for p in ours
                        )
                    )
                )
            missing = sorted(set(need) - {p.source_id for p in ours})
            print(f"{q['id']:<10}{len(need):>6}{poc[-1]:>7.0%}{every[-1]:>7.0%}{shown[-1]:>7.0%}  {missing}")
    print(f"\nRequired books in the top {TOP}, {len(questions)} development questions:")
    print(f"  PoC vector search          {mean(poc)}")
    print(f"  full text, all passages    {mean(every)}")
    print(f"  full text, showable only   {mean(shown)}")
    print(
        f"Key facts whose page is found: {mean(facts)} of {len(facts)}. Slowest search: {max(seconds):.2f} s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
