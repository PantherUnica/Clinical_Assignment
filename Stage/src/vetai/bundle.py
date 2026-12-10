"""The versioned bundle in effect: everything an answer depends on (Production plan §1, bundle rule).

Every audit event records it, so any answer can be traced to the exact software, corpus, models,
prompts and safety rules that produced it. Components fill in their version as they are built.
"""

from __future__ import annotations

from vetai import __version__
from vetai.verify import VERIFIER_VERSION

BUNDLE: dict[str, str] = {
    "app": __version__,
    "corpus": "none",
    "pharmacology": "none",
    "ontology": "none",
    "answer_model": "none",
    "embedding_model": "none",
    "verifier": VERIFIER_VERSION,
    "prompts": "none",
    "safety_rules": "none",
}
