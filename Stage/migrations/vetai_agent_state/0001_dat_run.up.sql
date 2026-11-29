-- One row per DAT run (Agent-State store). Child rows are added in Phase 4.
CREATE TABLE dat_run (
    run_id      UUID PRIMARY KEY,
    trace_id    UUID NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('dispatched', 'collected', 'complete', 'failed')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX dat_run_trace ON dat_run (trace_id);

GRANT SELECT, INSERT, UPDATE, DELETE ON dat_run TO vetai_app;
