-- Append-only, hash-chained audit (FR-022, SAF-007, ADR-009).
-- `body` is the canonical JSON that was hashed; `hash` = sha256(body); body includes prev_hash,
-- so each event is linked to the one before it and any edit or removal breaks the chain.
CREATE TABLE audit_event (
    event_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    trace_id     UUID NOT NULL,
    seq          INTEGER NOT NULL CHECK (seq >= 0),
    stage        TEXT NOT NULL,
    recorded_at  TIMESTAMPTZ NOT NULL,
    body         TEXT NOT NULL,
    prev_hash    CHAR(64) NOT NULL,
    hash         CHAR(64) NOT NULL UNIQUE,
    UNIQUE (trace_id, seq)
);

CREATE INDEX audit_event_trace ON audit_event (trace_id);

-- Nobody updates, deletes or truncates audit rows, whatever their role.
CREATE FUNCTION audit_event_is_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_event is append-only (% refused)', TG_OP;
END;
$$;

CREATE TRIGGER audit_event_no_update_delete
    BEFORE UPDATE OR DELETE ON audit_event
    FOR EACH ROW EXECUTE FUNCTION audit_event_is_append_only();

CREATE TRIGGER audit_event_no_truncate
    BEFORE TRUNCATE ON audit_event
    FOR EACH STATEMENT EXECUTE FUNCTION audit_event_is_append_only();

-- The running service may add and read events, nothing else.
GRANT SELECT, INSERT ON audit_event TO vetai_app;
