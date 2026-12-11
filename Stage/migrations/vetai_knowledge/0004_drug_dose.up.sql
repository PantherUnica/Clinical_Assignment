-- Doses as a formulary states them (FR-010). The service sees only the view served_dose: rows that two vets
-- approved exactly as they stand (Phase 2 ground rule 5).
CREATE TABLE drug_dose (
    dose_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    drug        TEXT NOT NULL CHECK (drug <> '' AND drug = lower(btrim(drug))),
    species     TEXT NOT NULL CHECK (species IN ('dog', 'cat')),
    amount_min  NUMERIC NOT NULL CHECK (amount_min > 0 AND amount_min < 'Infinity'),  -- NaN fails this too
    amount_max  NUMERIC CHECK (amount_max >= amount_min AND amount_max < 'Infinity'),
    unit        TEXT NOT NULL CHECK (unit IN ('mg/kg', 'mcg/kg', 'mg/m2', 'mL/kg', 'IU/kg',
                                              'mg/animal', 'mcg/animal', 'mL/animal')),
    route       TEXT NOT NULL CHECK (route IN ('PO', 'IV', 'IM', 'SC', 'topical', 'ophthalmic', 'otic',
                                               'inhaled', 'rectal', 'transdermal', 'intranasal')),
    frequency   TEXT,
    duration    TEXT,
    indication  TEXT,
    source_id   TEXT NOT NULL REFERENCES knowledge_source (source_id),
    page        INTEGER NOT NULL CHECK (page >= 1),
    quote       TEXT NOT NULL CHECK (btrim(quote) <> ''),
    -- What a review approves. Any change to the row changes this, so the old reviews stop counting.
    content_md5 CHAR(32) NOT NULL GENERATED ALWAYS AS (md5(
        drug || E'\x1f' || species || E'\x1f' || amount_min::text || E'\x1f' || coalesce(amount_max::text, '')
        || E'\x1f' || unit || E'\x1f' || route || E'\x1f' || coalesce(frequency, '')
        || E'\x1f' || coalesce(duration, '') || E'\x1f' || coalesce(indication, '')
        || E'\x1f' || source_id || E'\x1f' || page::text || E'\x1f' || quote
    )) STORED
);

CREATE TABLE drug_dose_review (
    dose_id     BIGINT NOT NULL REFERENCES drug_dose (dose_id),
    content_md5 CHAR(32) NOT NULL,
    reviewer    TEXT NOT NULL CHECK (btrim(reviewer) <> ''),
    credential  TEXT NOT NULL CHECK (btrim(credential) <> ''),
    approved    BOOLEAN NOT NULL,
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE VIEW served_dose WITH (security_barrier) AS
SELECT d.dose_id, d.drug, d.species, d.amount_min, d.amount_max, d.unit, d.route, d.frequency, d.duration,
       d.indication, d.source_id, d.page, d.quote
FROM drug_dose d
JOIN knowledge_source s ON s.source_id = d.source_id AND s.kind = 'formulary'
JOIN drug_dose_review r ON r.dose_id = d.dose_id AND r.content_md5 = d.content_md5
GROUP BY d.dose_id
HAVING count(DISTINCT lower(btrim(r.reviewer))) >= 2 AND bool_and(r.approved);

GRANT SELECT ON served_dose TO vetai_app;
