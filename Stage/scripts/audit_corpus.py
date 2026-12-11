"""Audit the book files and the PoC's text of them (P2-T01). Prints and writes counts, never book text.

python scripts/audit_corpus.py           write corpus/books.json and evals/reports/corpus_audit.md
python scripts/audit_corpus.py --check   exit 1 if any book file changed since the register was written
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date

from vetai.config import STAGE_DIR
from vetai.knowledge.corpus import POC, REGISTER, BookFile, changed, duplicates, quality, read_rows, register

REPORT = STAGE_DIR / "evals" / "reports" / "corpus_audit.md"


def share(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def write() -> None:
    books = register(POC / "books")
    REGISTER.parent.mkdir(exist_ok=True)
    REGISTER.write_text(
        json.dumps([asdict(b) for b in books], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    kept = [b for b in books if not b.skipped]
    lines = [
        "# Corpus audit",
        "",
        f"Written by `scripts/audit_corpus.py` on {date.today()}. Counts only, no book text.",
        "File hashes are in [`books.json`](../../corpus/books.json).",
        "",
        f"{len(books)} files, {len(kept)} used. Same file twice: "
        + ("; ".join(" = ".join(ids) for ids in duplicates(books)) or "none")
        + ".",
        "",
        "| Book | Edition | Pages | Scanned (OCR) | Pages with a damaged number | Printed page known "
        "| Chapter known | Section known | Passages | Start and end whole |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    total = total_whole = 0
    for b in kept:
        root = POC / "data" / "library"
        q = quality(
            read_rows(root / "pages" / f"{b.book_id}.jsonl"),
            read_rows(root / "chunks" / f"{b.book_id}.jsonl"),
        )
        total, total_whole = total + q.chunks, total_whole + q.whole_chunks
        lines.append(
            f"| {b.book_id} | {b.edition or 'not recorded'} | {q.pages:,} | {share(q.ocr, q.pages)} "
            f"| {q.damaged} | {share(q.printed, q.pages)} | {share(q.chapter, q.pages)} "
            f"| {share(q.section, q.pages)} | {q.chunks:,} | {share(q.whole_chunks, q.chunks)} |"
        )
    lines += [
        "",
        f"Passages are the PoC's. {total_whole:,} of {total:,} ({share(total_whole, total)}) start with a "
        "capital letter and end a sentence.",
        "",
        '"Damaged number" is a rough count by pattern: it misses wrong but believable numbers, and some',
        "hits are harmless.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    if not parser.parse_args().check:
        write()
        return 0
    saved = [BookFile(**b) for b in json.loads(REGISTER.read_text(encoding="utf-8"))]
    bad = changed(saved, POC / "books")
    print("Changed or missing: " + ", ".join(bad) if bad else f"{len(saved)} book files unchanged.")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
