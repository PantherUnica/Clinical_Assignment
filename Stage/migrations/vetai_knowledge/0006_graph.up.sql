-- The knowledge graph's links from a medical code to a passage that names it (ADR-004). A link without a
-- passage cannot exist. Links between codes are in ontology_is_a. Written by scripts/build_graph.py.
CREATE TABLE graph_mention (
    passage_id TEXT NOT NULL REFERENCES passage (passage_id) ON DELETE CASCADE,
    source_id  TEXT NOT NULL,
    code       TEXT NOT NULL,
    PRIMARY KEY (source_id, code, passage_id),
    FOREIGN KEY (source_id, code) REFERENCES ontology_concept (source_id, code) ON DELETE CASCADE
);
CREATE INDEX graph_mention_passage ON graph_mention (passage_id);

GRANT SELECT ON graph_mention TO vetai_app;
