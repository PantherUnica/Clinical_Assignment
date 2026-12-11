-- The chapter a passage is in, from the book's bookmarks and running heads. For finding passages only: it may be
-- that of the passage next to it, so it is never shown and never confirms a species or a drug.
-- Written by scripts/add_chapters.py.
ALTER TABLE passage ADD COLUMN chapter TEXT;

-- A vet's review is kept for good. A row that was rejected by mistake is entered again as a new row.
CREATE FUNCTION drug_dose_review_is_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'drug_dose_review is append-only (% refused)', TG_OP;
END;
$$;

CREATE TRIGGER drug_dose_review_no_update_delete
    BEFORE UPDATE OR DELETE ON drug_dose_review
    FOR EACH ROW EXECUTE FUNCTION drug_dose_review_is_append_only();

CREATE TRIGGER drug_dose_review_no_truncate
    BEFORE TRUNCATE ON drug_dose_review
    FOR EACH STATEMENT EXECUTE FUNCTION drug_dose_review_is_append_only();
