"""The versioned bundle in effect: everything an answer depends on (Production plan §1, bundle rule).

Every audit event records it, so any answer can be traced to the exact software, corpus, models,
prompts and safety rules that produced it. Components fill in their version as they are built.
"""

from __future__ import annotations

import json

from vetai import __version__
from vetai.config import STAGE_DIR
from vetai.verify import VERIFIER_VERSION

# Written by scripts/knowledge_version.py.
# shortcut: the file is trusted, not compared with the database; compare at start-up once answers use it.
_FILE = STAGE_DIR / "corpus" / "version.json"
KNOWLEDGE: dict[str, str] = json.loads(_FILE.read_text(encoding="utf-8")) if _FILE.exists() else {}

BUNDLE: dict[str, str] = {
    "app": __version__,
    "corpus": KNOWLEDGE.get("corpus", "none"),
    "pharmacology": KNOWLEDGE.get("pharmacology", "none"),
    "ontology": KNOWLEDGE.get("ontology", "none"),
    "graph": KNOWLEDGE.get("graph", "none"),
    "answer_model": "none",
    "embedding_model": KNOWLEDGE.get("embedding_model", "none"),
    "verifier": VERIFIER_VERSION,
    "prompts": "none",
    "safety_rules": "none",
}
