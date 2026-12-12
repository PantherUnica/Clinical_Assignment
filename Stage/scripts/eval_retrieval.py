"""Measure retrieval (P2-T04). Prints IDs and rates, never book text.

python scripts/eval_retrieval.py           every method, on the development questions
python scripts/eval_retrieval.py --gate    the chosen method, on the PoC's test questions: spent (P2-D5)
python scripts/eval_retrieval.py --gate2   the chosen method, on the 30 new test questions: once only (P2-D7)
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable
from typing import Any

import psycopg

from vetai.config import STAGE_DIR, Database, DbRole, get_settings
from vetai.db import connect
from vetai.evaluation.questions import (
    QUESTIONS,
    load_gate_questions,
    load_page_questions,
    load_questions,
    required_book_recall,
)
from vetai.graph import find, search_graph
from vetai.models.embedding import Embedder, Vectors
from vetai.retrieval import search
from vetai.retrieval.fulltext import Found
from vetai.retrieval.hybrid import capped, hybrid, nearest

TOP = 6
GATE = STAGE_DIR / "evals" / "reports" / "retrieval_gate.json"
GATE2 = STAGE_DIR / "evals" / "reports" / "retrieval_gate_v2.json"


def mean(values: list[float]) -> str:
    return f"{100 * sum(values) / len(values):.0f}%"


def graph_first(conn: psycopg.Connection, question: str, vector: Vectors) -> list[Found]:
    found = capped(search_graph(conn, question, vector), limit=TOP)
    return found or hybrid(conn, question, vector, limit=TOP)


def gate(new: bool) -> int:
    """Exit test 1 of Phase 2. The file is made before anything is scored, so a second run is refused."""
    out = GATE2 if new else GATE
    out.touch(exist_ok=False)
    poc_file = QUESTIONS.parent / "runs" / "pipeline_openai_gpt-5.5_test.jsonl"
    poc_rows = {r["id"]: r for r in map(json.loads, poc_file.read_text(encoding="utf-8").splitlines())}
    embedder = Embedder()
    rows = []
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        for q in load_gate_questions(gate=True) if new else load_questions("test", gate=True):
            result = find(conn, q["question"], embedder.question(q["question"]), limit=TOP)
            found = [p.source_id for p in result.passages]
            poc = [p["book_id"] for p in poc_rows[q["id"]]["passages"][:TOP]] if not new else []
            pages = [
                any(
                    p.source_id == fact["book_id"] and p.page_start <= fact["pdf_page"] <= p.page_end
                    for p in result.passages
                )
                for fact in q["key_facts"]
            ]
            rows.append(
                {
                    "id": q["id"],
                    "books": required_book_recall(q["required_books"], found),
                    "poc_books": required_book_recall(q["required_books"], poc),
                    "fact_pages": f"{sum(pages)} of {len(pages)}",
                    "by": result.by,
                    "missing": sorted(set(q["required_books"]) - set(found)),
                }
            )
    hit, total = (sum(int(str(r["fact_pages"]).split(" of ")[i]) for r in rows) for i in (0, 1))
    report = {
        "questions": len(rows),
        "books": mean([float(str(r["books"])) for r in rows]),
        "poc_books": "not run on these" if new else mean([float(str(r["poc_books"])) for r in rows]),
        "fact_pages": f"{hit} of {total}",
        "rows": rows,
    }
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=1))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", action="store_true")
    parser.add_argument("--gate2", action="store_true")
    args = parser.parse_args()
    if args.gate or args.gate2:
        return gate(args.gate2)
    questions = load_questions("dev")
    poc_file = QUESTIONS.parent / "runs" / "retrieval_dev_cap2.jsonl"
    poc_rows = {r["id"]: r for r in map(json.loads, poc_file.read_text(encoding="utf-8").splitlines())}
    poc = [
        required_book_recall(
            q["required_books"], [p["book_id"] for p in poc_rows[q["id"]]["retrieved"][:TOP]]
        )
        for q in questions
    ]
    paged = load_page_questions()
    print(f"{len(paged)} one-book questions (page), {len(questions)} multi-book ones; top {TOP} passages")
    print(f"{'':<28}{'page':>6}{'books':>7}{'fact pages':>12}{'slowest':>9}")
    print(f"{'PoC vector search':<28}{'':>6}{mean(poc):>7}")
    embedder = Embedder()
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        methods: dict[str, Callable[[str], list[Found]]] = {
            "full text, all passages": lambda q: search(conn, q, limit=TOP, showable_only=False),
            "full text, showable": lambda q: search(conn, q, limit=TOP),
            "meaning, showable": lambda q: capped(nearest(conn, embedder.question(q)), limit=TOP),
            "both, showable": lambda q: hybrid(conn, q, embedder.question(q), limit=TOP),
            "graph only": lambda q: capped(search_graph(conn, q, embedder.question(q)), limit=TOP),
            "graph first, then both": lambda q: graph_first(conn, q, embedder.question(q)),
            "joined (chosen)": lambda q: find(conn, q, embedder.question(q), limit=TOP).passages,
        }
        for name, method in methods.items():
            right = [
                float(
                    any(
                        (f.source_id, n) in pages
                        for f in method(q)
                        for n in range(f.page_start, f.page_end + 1)
                    )
                )
                for q, pages in paged
            ]
            books: list[float] = []
            facts: list[float] = []
            seconds = []
            missing: dict[str, Any] = {}
            for q in questions:
                started = time.perf_counter()
                found = method(q["question"])
                seconds.append(time.perf_counter() - started)
                books.append(required_book_recall(q["required_books"], [f.source_id for f in found]))
                if gone := sorted(set(q["required_books"]) - {f.source_id for f in found}):
                    missing[q["id"]] = gone
                for fact in q["key_facts"]:
                    on_page = [
                        f.page_start <= fact["pdf_page"] <= f.page_end
                        for f in found
                        if f.source_id == fact["book_id"]
                    ]
                    facts.append(float(any(on_page)))
            print(
                f"{name:<28}{mean(right):>6}{mean(books):>7}{mean(facts):>12}{max(seconds):>8.1f}s"
                f"  missing: {missing}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
