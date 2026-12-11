"""How many good development claims can be shown on the new passages (P2-T02.5). Prints counts only.

python scripts/eval_showable.py
"""

from __future__ import annotations

import re
from collections import Counter

from vetai.config import Database, DbRole, get_settings
from vetai.contracts import Species
from vetai.contracts.verification import Passage, VerifierConfig
from vetai.db import connect
from vetai.evaluation.datasets import load_claim_set, load_manifest
from vetai.text import match_key
from vetai.text.clinical import species_mentions
from vetai.verify.excerpt import book_words
from vetai.verify.gate import verify_prepared
from vetai.verify.prepare import prepare


def without_bullets(quote: str) -> str:
    """The PoC read Blackwell's bullets as the letter "r". The new passages do not hold them."""
    return re.sub(r"(?<![\w.])r (?=[A-Z])", "", quote)


def letters(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def main() -> int:
    claims = load_claim_set(load_manifest("poc_claims_dev_v1"))
    with connect(get_settings(), Database.KNOWLEDGE, DbRole.APP) as conn:
        rows = conn.execute("SELECT passage_id, section, body, showable, reasons FROM passage").fetchall()
    stored = [(i, section, body, letters(body), ok, reasons) for i, section, body, ok, reasons in rows]
    counts: Counter[str] = Counter()
    blocked: Counter[str] = Counter()
    for case in claims.cases:
        quote = without_bullets(case.claim.quote)
        wanted = letters(quote)
        holding = [s for s in stored if wanted in s[3]]
        if not holding:
            counts["quote not in one passage"] += 1
            continue
        usable = [s for s in holding if s[4]]
        if not usable:
            counts["its passage may not be shown"] += 1
            blocked.update(holding[0][5])
            continue
        named = {m.species for m in species_mentions(match_key(case.claim.text))}
        asked = next((s for s in Species if s.value in named), None)
        results = []
        for passage_id, section, body, *_ in usable:
            prepared = prepare(Passage(source_id=passage_id, text=body, section=section))
            claim = case.labelled_claim.model_copy(update={"source_ids": [passage_id], "quote": quote})
            if not verify_prepared(claim, {passage_id: prepared}, VerifierConfig()).verified:
                results.append("refused by the verifier")
                continue
            reason = book_words(prepared, claim, asked).reason
            results.append("shown" if reason is None else f"not shown: {reason.value}")
        counts["shown" if "shown" in results else results[0]] += 1
    total = len(claims.cases)
    for name, n in counts.most_common():
        print(f"{n:>5} ({n / total:.0%})  {name}")
    print(f"{total:>5}         good development claims\nWhy passages may not be shown: {dict(blocked)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
