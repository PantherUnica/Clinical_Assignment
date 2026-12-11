-- Book passages, each with the page it came from (FR-009, NFR-009). Written by scripts/load_corpus.py.
CREATE TABLE passage (
    passage_id  TEXT PRIMARY KEY,
    source_id   TEXT NOT NULL REFERENCES knowledge_source (source_id),
    section     TEXT,
    body        TEXT NOT NULL CHECK (body <> ''),
    body_sha256 CHAR(64) NOT NULL,
    page_start  INTEGER NOT NULL CHECK (page_start >= 1),
    page_end    INTEGER NOT NULL CHECK (page_end >= page_start),
    scanned     BOOLEAN NOT NULL,
    reasons     TEXT[] NOT NULL,  -- why it may not be shown to a vet; empty if it may
    searchable  BOOLEAN NOT NULL,
    showable    BOOLEAN NOT NULL GENERATED ALWAYS AS (cardinality(reasons) = 0) STORED,
    words       TSVECTOR NOT NULL GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(section, '')), 'A') || to_tsvector('english', body)
    ) STORED
);

CREATE INDEX passage_words ON passage USING gin (words);
CREATE INDEX passage_source ON passage (source_id);

-- The running service may only read knowledge.
GRANT SELECT ON passage TO vetai_app;
