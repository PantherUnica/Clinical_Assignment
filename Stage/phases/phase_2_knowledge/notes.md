# Phase 2 notes

## Log

- **2026-12-11** The user approved Phase 1 and asked to start Phase 2. Planned in full cards.
- **2026-12-11** Corpus audit run (P2-T01.1, P2-T01.2): `evals/reports/corpus_audit.md`. The PoC's page text
  has no line breaks, so its headings cannot be recovered: the PDFs must be read again (P2-D1).
- **2026-12-11** The user approved PyMuPDF and the book list, and chose a graph first with passages as the
  fallback (P2-D3). They asked what the models are for, so the model download is **not** approved yet.

## Checkpoint, 2026-12-11

- **Done:** 16 books read again with their lines kept (`scripts/extract_pages.py`, under 5 minutes). One page
  of about 14,300 compared lost more than 2% of the PoC's words. `tests/safety/test_page_lines.py` was seen
  failing first (no module yet).
- **Not good enough yet:** the reading-order check flags 65% to 96% of pages in seven books, mostly for
  figures, captions and tables. Flagging whole pages would throw away most of those books.
- **Raised digits:** half of Ettinger's pages (4,511 of 9,021) hold a superscript digit, probably
  references. A passage with one beside a dose must not be shown.
- **Next three actions:**
  1. Mark the line where the order jumps, not the page (P2-T02.1). The passage builder breaks there, and
     shows nothing after a jump until the next heading.
  2. Build passages from headings (P2-T02.2), safety tests first.
  3. The passage table and loader (P2-T02.3).

## Found: book passages are in git

`PoC/eval/multibook/frozen_contexts.jsonl` (707 KB, in git and pushed) holds retrieved book passages in
full. This breaks `ground_rules.md` section 5. Other PoC result files hold short claims taken from the books.
`PoC/` is frozen and agents do not run git, so nothing was changed. Removing it from history is the user's
decision.

## Waiting on the user

| Decision | Blocks |
|---|---|
| Install ML packages and download embedding models | P2-T03 |
| Calls to PubMed Central | P2-T06 |
| A vet (VET-1) | P2-T07.3 |
| Book passages in git | Nothing, but the files are already pushed |
