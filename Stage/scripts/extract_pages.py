"""Read the kept books again, line by line (P2-T02.1). Prints counts, never book text.

    python scripts/extract_pages.py [book_id ...]

Writes one file per book to %LOCALAPPDATA%/vetai/corpus/pages. Scanned pages use the PoC's saved OCR text.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict

import pymupdf  # type: ignore[import-untyped, unused-ignore]

from vetai.config import local_root
from vetai.knowledge.corpus import POC, REGISTER, read_rows
from vetai.knowledge.pages import margin_lines, missing_share, ocr_lines, order_jumps, page_lines

LEFT_OUT = {"vaccination-schedule"}  # the user's decision P2-D2; the duplicate is skipped in the register
TEXT_ONLY = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES
FEW_CHARS = 20  # a page with less text than this is an image


def extract(book: dict[str, str]) -> str:
    book_id = book["book_id"]
    library = POC / "data" / "library"
    poc = {p["pdf_page"]: p for p in read_rows(library / "pages" / f"{book_id}.jsonl")}
    out_dir = local_root() / "corpus" / "pages"
    out_dir.mkdir(parents=True, exist_ok=True)
    part = out_dir / f"{book_id}.part"
    pages = scanned = doubtful = raised = compared = lossy = 0
    with (
        pymupdf.open(POC / "books" / book["file"]) as doc,  # type: ignore[no-untyped-call]
        part.open("w", encoding="utf-8", newline="\n") as f,
    ):
        for number, page in enumerate(doc, start=1):
            lines = page_lines(page.get_text("dict", flags=TEXT_ONLY))
            cached = library / "ocr_cache" / book_id / f"page_{number:05d}.txt"
            ocr = sum(len(x.text) for x in lines) < FEW_CHARS and cached.exists()
            if ocr:
                lines = ocr_lines(cached.read_text(encoding="utf-8"))
            size = (page.rect.width, page.rect.height)
            jumps, margin = order_jumps(lines, *size), margin_lines(lines, *size)
            known = poc.get(number)
            pages, scanned, doubtful = pages + 1, scanned + ocr, doubtful + bool(jumps)
            raised += any(x.raised_digit for x in lines)
            if known and not known["ocr"]:
                compared += 1
                lossy += missing_share(known["text"], lines) > 0.02
            row = {
                "pdf_page": number,
                "printed_page": known["printed_page"] if known else None,
                "chapter": known["chapter"] if known else None,
                "content": known is not None,  # False: the PoC dropped it as an index, contents or blank page
                "ocr": ocr,
                "jumps": jumps,
                "margin": margin,
                "lines": [asdict(x) for x in lines],
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        total = doc.page_count
    if pages != total:
        raise RuntimeError(f"{book_id}: read {pages} of {total} pages")
    part.replace(out_dir / f"{book_id}.jsonl")
    return (
        f"| {book_id} | {pages:,} | {scanned:,} | {doubtful:,} ({100 * doubtful / pages:.0f}%) "
        f"| {raised:,} | {lossy:,} of {compared:,} |"
    )


def main() -> int:
    pymupdf.TOOLS.mupdf_display_errors(False)  # type: ignore[no-untyped-call]
    wanted = set(sys.argv[1:])
    print(
        "| Book | Pages | Scanned | Order doubtful | With a raised digit | Lost over 2% of the PoC's words |"
    )
    print("|---|---:|---:|---:|---:|---:|")
    for book in json.loads(REGISTER.read_text(encoding="utf-8")):
        if book["skipped"] or book["book_id"] in LEFT_OUT or (wanted and book["book_id"] not in wanted):
            continue
        print(extract(book), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
