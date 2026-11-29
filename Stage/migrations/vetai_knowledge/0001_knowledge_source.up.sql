-- Every ingested source, with its licence and date (DP-006, AI-009). Written by ingestion (Phase 2).
CREATE TABLE knowledge_source (
    source_id       TEXT PRIMARY KEY,
    kind            TEXT NOT NULL CHECK (kind IN ('book', 'article', 'ontology', 'formulary', 'guideline')),
    title           TEXT NOT NULL,
    edition         TEXT,
    published       DATE,
    file_sha256     CHAR(64),
    licence_status  TEXT NOT NULL DEFAULT 'unknown'
                    CHECK (licence_status IN ('cleared', 'not_cleared', 'unknown')),
    licence_note    TEXT,
    added_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- The running service may only read knowledge.
GRANT SELECT ON knowledge_source TO vetai_app;
