-- Development and test only: the migration runner refuses to go down in production.
DROP TABLE audit_event;
DROP FUNCTION audit_event_is_append_only();
