# Phase 2 ground rules

These add to [`../../../ground_rules.md`](../../../ground_rules.md) and [`../../ground.md`](../../ground.md).

1. **Book text stays on this laptop.** Passages, page text and vectors live in the local database or in
   `%LOCALAPPDATA%\vetai\corpus\`. Reports, tests and logs hold counts and IDs, never book text.
2. **`PoC/` and `SQL_Dump/` are read, never written.**
3. **A passage says what the page says.** Ingestion never rewords, corrects or fills in text. A doubtful
   number, boundary or drug name marks the passage as not showable.
4. **The Phase 1 gate is not loosened** to raise the share of answers shown. The passages must improve.
5. **No drug row is served without a vet's review**, enforced by the database, not only by code.
6. **Tune on development questions.** The 31 held-out questions are scored once, at the gate. The Phase 1
   held-out claims are spent and are not read again.
7. **Nothing is downloaded or sent out without the user's yes**: packages, models, articles.
8. **Safety tests come before the code** and are seen failing first; that run is recorded in `notes.md`.
