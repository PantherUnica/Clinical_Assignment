# Phase 2 assumptions and decisions

Cross-phase decisions are in [`../../docs/decisions/`](../../docs/decisions/).

## P2-D1 · How to read the PDFs again (A, approved by the user 2026-12-11)

The PoC joined every line of a page into one, so headings were lost and cannot be recovered from its text.

| Option | For | Against |
|---|---|---|
| **A. PyMuPDF, as the PoC used** | Gives font size and position, so headings and columns can be told apart | A new package; its free licence (AGPL) needs a legal check before the product ships. Kept at version 1: version 2 also installs a layout model whose licence is not stated. It is a development tool only, not part of the service |
| B. `pdftotext`, already installed with Git | Nothing to install | No font sizes; headings must be guessed, and a wrong guess can misplace a warning; version 4.00 from 2017 |
| C. Keep the PoC's text | No work | No headings: this is why only 6% of claims can be shown |

**Why A:** a heading that is guessed wrongly is the failure the Phase 1 reviews kept finding.

## P2-D2 · Which books go in (accepted by the user, 2026-12-11)

| Decision | Why |
|---|---|
| Leave out the duplicate WSAVA file | Same bytes |
| Leave out the vaccination schedule | 8 pages, with no author, publisher or edition recorded |
| Keep the dictionary out of search results | 5,041 passages that could crowd out the textbooks, and 33% are whole |
| Load Muller and Kirk, but never show its doses | Every page was scanned, and a misread digit cannot be seen |

## P2-D3 · Graph first, passages as the fallback

The user's choice, 2026-12-11. Details in [`ADR-004`](../../docs/decisions/ADR-004-textbook-store.md).

## P2-D4 · No separate ingest role yet

ADR-002 plans a database role that can only write knowledge. For now the loader uses `vetai_migrator`, which
the service never holds. A new role means a new password; add it before anyone but the user loads data.

## P2-D5 · Join the graph with the search (Claude, 2026-12-11; the user may change it)

Chosen on the 8 development questions, **before** the held-out questions were run. Top 6 passages:

| Method | Required books | Right page, of 19 facts |
|---|---:|---:|
| PoC | 67% | 39% by the PoC's own measure |
| Full text | 83% | 11% |
| Meaning (bge-base) | **90%** | 11% |
| Full text and meaning | 79% | 16% |
| Graph first (P2-D3 as decided) | 73% | 5% |
| **Graph, full text and meaning joined** | 79% | **21%** |

- **The graph asked first is worse than passages alone**, which ADR-004 said the user must be told.
- Joined, the graph adds one right page and loses no book, so it stays, as one of three rankings.
- Meaning alone finds more books, but the right page matters more to a vet, and full text is what finds an
  exact drug name. With 8 questions none of these gaps is certain.

## P2-D6 · After the missed gate: improve the search first (the user, 2026-12-11)

Each passage is now also found by its **chapter**, from the PDF's bookmarks and running heads, and the graph's
ranking counts a quarter as much as the others. Chosen on development questions only, now with 151 more:
questions about one book, with the page that answered them.

| Top 6 | Right page (151) | Books (8 multi-book) | Right page (19 facts) |
|---|---:|---:|---:|
| At the gate (P2-D5) | 69% | 79% | 21% |
| **Now** | **81%** | **80%** | **32%** |

- A chapter may be the next passage's, so it is never shown and never confirms a species or a drug. It may
  only help to find a passage, or rule one out that is about another animal.
- Words and meaning without the graph score the same (82%, 76%, 26%): the graph earns little.

## P2-D7 · A new gate of 30 questions, target 95% (the user, 2026-12-12)

The PoC's 31 test questions were spent at P2-D5. The user asked for 30 new ones and for at least 95%.

- **Pages drawn first, by code.** `scripts/sample_gate.py` (seed 20261212) drew 11 two-book topics
  (bookmark titles shared by two books, at most 2 per book pair) and 19 one-book pages. Reference sections,
  dictionaries, vaccination schedules and generic headings are left out. One redraw: the drawn Ettinger page
  was a reference list, so the next clinical page was taken, under a rule written down before searching.
- **Questions written by Claude** from those pages, each with the book(s) and page(s) holding the answer. Not
  written by a vet. Locked by SHA-256 before any search; kept outside git, as they quote the books.
- **Scored like the 69%:** required-book recall at 6, once, by `eval_retrieval.py --gate2`. The fact pages are
  reported beside it.
- **Tuned on development questions only:** one passage per book instead of two.

| Top 6, development | Right page (151) | Right book (151) | Books (8 multi-book) |
|---|---:|---:|---:|
| Two per book (P2-D6) | 81% | 94% | 80% |
| **One per book** | **79%** | **99%** | **94%** |

- The cost: a second passage from the best book gives way to another book, so the right page drops 2 points.
- Book recall is easier than the right page. A high gate score says the right books are found, not that the
  answer's page is.

## Assumptions

| ID | Assumption | If wrong |
|---|---|---|
| P2-A1 | Headings can be told from body text by font | The books concerned get shorter, unheaded passages, whose doses are not shown |
| P2-A2 | The laptop can embed about 36,000 passages overnight | A smaller model, or fewer books |
