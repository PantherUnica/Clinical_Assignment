# Ground rules: `db/` and `migrations/`

Adds to `Stage/ground.md`.

1. **Four databases stay separate** (ADR-002): knowledge, patient, agent state, audit. No code joins
   or copies data across them.
2. **The running service connects only as `vetai_app`.** Setup uses the superuser; migrations use
   `vetai_migrator`. Never give `vetai_app` more privilege to make something work.
3. **Grants live in migrations**, next to the table they protect, and every forbidden action has a test
   in `tests/integration/test_db_roles.py`.
4. **Audit is append only.** No migration or script updates or deletes audit rows. The audit table's
   triggers stay in place.
5. **Migrations are never edited after they are applied** anywhere; write a new one. Versions run
   1, 2, 3 without gaps, and every `.up.sql` has a working `.down.sql`.
6. **Knowledge rows carry provenance and licence** from day one (NFR-009, DP-006).
