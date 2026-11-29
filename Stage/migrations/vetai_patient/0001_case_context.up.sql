-- A clinical case and its context (FR-002, FR-003). Patient details are added in Phase 5.
CREATE TABLE case_context (
    case_id     UUID PRIMARY KEY,
    species     TEXT CHECK (species IN ('dog', 'cat')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON case_context TO vetai_app;
