-- Medical codes: SNOMED CT, VeNom and LOINC (FR-005). Written by scripts/load_ontology.py.
CREATE TABLE ontology_concept (
    source_id TEXT NOT NULL REFERENCES knowledge_source (source_id),
    code      TEXT NOT NULL CHECK (code <> ''),
    name      TEXT NOT NULL CHECK (name <> ''),
    kind      TEXT,
    PRIMARY KEY (source_id, code)
);

CREATE TABLE ontology_term (
    source_id TEXT NOT NULL,
    code      TEXT NOT NULL,
    term      TEXT NOT NULL CHECK (term <> ''),
    term_key  TEXT NOT NULL GENERATED ALWAYS AS (lower(regexp_replace(btrim(term), '[[:space:]]+', ' ', 'g'))) STORED,
    FOREIGN KEY (source_id, code) REFERENCES ontology_concept (source_id, code)
);
CREATE INDEX ontology_term_key ON ontology_term (term_key);
CREATE INDEX ontology_term_code ON ontology_term (source_id, code);

CREATE TABLE ontology_is_a (
    source_id TEXT NOT NULL,
    code      TEXT NOT NULL,
    parent    TEXT NOT NULL,
    PRIMARY KEY (source_id, code, parent),
    FOREIGN KEY (source_id, code) REFERENCES ontology_concept (source_id, code),
    FOREIGN KEY (source_id, parent) REFERENCES ontology_concept (source_id, code)
);
CREATE INDEX ontology_is_a_parent ON ontology_is_a (source_id, parent);

GRANT SELECT ON ontology_concept, ontology_term, ontology_is_a TO vetai_app;
