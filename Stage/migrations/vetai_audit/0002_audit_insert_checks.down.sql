-- Development and test only: the migration runner refuses to go down in production.
DROP TRIGGER audit_event_check_insert ON audit_event;
DROP FUNCTION audit_event_check_insert();
ALTER TABLE audit_event DROP CONSTRAINT audit_event_prev_hash_unique;
