-- The database itself checks every new audit event (security review item 2).
--
-- What the audit chain guarantees, precisely (supersedes the comment in 0001, which overstated it):
--   * vetai_app can only INSERT and SELECT. It cannot update, delete or truncate events.
--   * Triggers block UPDATE, DELETE and TRUNCATE for every role, including the table owner.
--   * This migration makes every INSERT prove it is the next link: correct hash of its body, linked to
--     the current last event, body fields equal to the columns, next seq for its trace, and a time not
--     earlier than the last event. A second event claiming the same predecessor is refused (no forks).
--   * Edits or deletions in the middle of the chain are detected by verify_chain().
-- What it does NOT guarantee (recorded in ADR-009; fixed before the pilot under SD-7):
--   * A superuser or the table owner can disable triggers and rewrite or cut off the end of the chain
--     consistently, because the hash is not keyed. Detecting that needs the head hash recorded
--     somewhere they cannot reach (an external anchor) or a keyed hash (HMAC).

ALTER TABLE audit_event ADD CONSTRAINT audit_event_prev_hash_unique UNIQUE (prev_hash);

CREATE FUNCTION audit_event_check_insert() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    body_json    jsonb;
    last_hash    text;
    last_time    timestamptz;
    next_seq     integer;
BEGIN
    IF NEW.hash IS DISTINCT FROM encode(sha256(convert_to(NEW.body, 'UTF8')), 'hex') THEN
        RAISE EXCEPTION 'audit_event: hash does not match body';
    END IF;

    body_json := NEW.body::jsonb;
    IF body_json ->> 'prev_hash' IS DISTINCT FROM NEW.prev_hash
       OR body_json ->> 'trace_id' IS DISTINCT FROM NEW.trace_id::text
       OR (body_json ->> 'seq')::integer IS DISTINCT FROM NEW.seq
       OR body_json ->> 'stage' IS DISTINCT FROM NEW.stage
       OR (body_json ->> 'recorded_at')::timestamptz IS DISTINCT FROM NEW.recorded_at THEN
        RAISE EXCEPTION 'audit_event: columns do not match the hashed body';
    END IF;

    SELECT hash, recorded_at INTO last_hash, last_time
      FROM audit_event ORDER BY event_id DESC LIMIT 1;
    IF NEW.prev_hash IS DISTINCT FROM COALESCE(last_hash, repeat('0', 64)) THEN
        RAISE EXCEPTION 'audit_event: prev_hash does not link to the last event';
    END IF;
    IF last_time IS NOT NULL AND NEW.recorded_at < last_time THEN
        RAISE EXCEPTION 'audit_event: recorded_at is earlier than the last event';
    END IF;

    SELECT COALESCE(MAX(seq) + 1, 0) INTO next_seq FROM audit_event WHERE trace_id = NEW.trace_id;
    IF NEW.seq IS DISTINCT FROM next_seq THEN
        RAISE EXCEPTION 'audit_event: seq % is not the next in its trace (expected %)', NEW.seq, next_seq;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER audit_event_check_insert
    BEFORE INSERT ON audit_event
    FOR EACH ROW EXECUTE FUNCTION audit_event_check_insert();
