# Ontology audit

What is in the two dumps in `SQL_Dump/` (P2-T05.1). Read on 2026-12-11 with `scripts/audit_ontology.py`,
which streams them in under a minute and never writes to them. 101 tables; nearly half hold no rows.

## What each set holds

| Set | In the dump | Active | Release | Use |
|---|---:|---:|---|---|
| SNOMED CT concepts | 562,815 | 414,120 | Newest change dated 2025-12-01; includes 35,875 active concepts of the veterinary module | Yes, 404,754: see gap 1 |
| SNOMED CT names (English) | 1,658,586 | 1,042,166 on active concepts | same | Yes |
| SNOMED CT "is a" links | - | 666,466 | same | Yes |
| VeNom terms | 11,055 | 9,475 | Not stated | Yes, the active ones |
| LOINC | 96,241 | 96,241 | Not stated | Yes |

## The counts that did not agree (finding F3)

- **VeNom.** All three counts are right. 11,055 terms, of which 1,580 are retired, leaves 9,475 active (the
  ones with embeddings). 6,405 of those are a diagnosis, a procedure or a lab test (`standards.venom`).
- **LOINC.** The two copies are identical, row for row. One is loaded.

## Gaps

1. **9,366 active SNOMED CT concepts have no English name in the dump.** They cannot be found by text and are
   not loaded. Another 6,099 have lost their full name but kept a synonym, and are loaded under
   that. Plain "Hyperthyroidism" was among the lost names, so each full name is also loaded without
   its tag, such as "(disorder)". A complete SNOMED CT release would close this gap.
2. **The ready-made SNOMED CT hierarchy is only two levels deep.** The "is a" links themselves are complete,
   so those are loaded instead.
3. **VeNom's "is a" links name a parent but give no code for it** (21,675 of 21,680). Almost none are loaded.
4. **4,233 retired LOINC codes are listed, but the retired codes themselves are not in the table.** Not loaded.
5. **No licence or release record for any set** (`docs/licences.md`). Loaded as `not_cleared`: for
   development on this laptop, not for shipping.

## Not loaded, on purpose

- **The other `kb` tables**, among them lab thresholds, ECG thresholds, "clinical logic gates" and care
  plans. They have no page, quote or named reviewer that can be checked. A number from them must never reach a
  vet.
- **The stored embeddings** (about 14 GB). They need an outside service (OpenAI) to search with.
