-- The search model's vectors (P2-T03.3). Kept by the text they were made from, so that loading a book again
-- does not mean making its vectors again.
ALTER TABLE passage ADD COLUMN input_md5 CHAR(32) NOT NULL
    GENERATED ALWAYS AS (md5(coalesce(section, '') || E'\n' || body)) STORED;
CREATE INDEX passage_input ON passage (input_md5);

CREATE TABLE passage_vector (
    input_md5  CHAR(32) NOT NULL,
    model      TEXT NOT NULL,
    part       INTEGER NOT NULL CHECK (part >= 0),  -- a long passage is read in several parts
    embedding  VECTOR(768) NOT NULL,
    PRIMARY KEY (input_md5, model, part)
);
ALTER TABLE passage_vector ALTER COLUMN embedding SET STORAGE PLAIN;  -- read in full for every search

GRANT SELECT ON passage_vector TO vetai_app;
