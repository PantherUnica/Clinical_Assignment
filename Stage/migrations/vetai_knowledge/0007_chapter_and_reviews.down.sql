DROP TRIGGER drug_dose_review_no_truncate ON drug_dose_review;
DROP TRIGGER drug_dose_review_no_update_delete ON drug_dose_review;
DROP FUNCTION drug_dose_review_is_append_only();
ALTER TABLE passage DROP COLUMN chapter;
