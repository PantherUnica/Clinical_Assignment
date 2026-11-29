# Ground rules: `audit/`

Adds to `Stage/ground.md`. This is safety-critical code: changes get a separate safety review.

1. **Audit is required, not optional.** If an event cannot be written, raise `AuditUnavailableError`;
   the pipeline then returns `blocked` and no answer (ADR-009).
2. **Never catch `AuditUnavailableError` and carry on.**
3. **Append only.** No code path updates or deletes events; the database triggers enforce it too.
4. **The hash covers everything stored in `body`.** Anything needed to reconstruct a query goes in the
   payload, so it is protected by the chain.
5. **Audit may hold clinical content** (question text, answers), because reconstruction needs it
   (FR-022). Logs may not. Keep the two separate.
