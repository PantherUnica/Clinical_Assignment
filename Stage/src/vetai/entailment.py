"""The entailment layer: a model that may only turn an accepted claim into a rejected one (P1-T05.6).

It wraps the deterministic verifier and lives outside `verify/`, which holds no model calls. No real model
is installed yet, so nothing builds this outside tests. If the model errors, the error rises and the
pipeline blocks the answer.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from vetai.contracts import Claim
from vetai.contracts.verification import Passage, RejectReason, VerificationResult
from vetai.models.gateway import EntailmentLabel, ModelProvider
from vetai.verify import Verifier


class EntailmentVerifier:
    def __init__(self, inner: Verifier, provider: ModelProvider) -> None:
        self.inner = inner
        self.provider = provider

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        result = self.inner.verify(claims, passages)
        texts = {p.source_id: p.text for p in passages}
        verdicts = []
        models: set[str] = set()
        for claim, verdict in zip(claims, result.verdicts, strict=True):
            if verdict.verified:
                quote = texts[verdict.source_id or ""][verdict.quote_start : verdict.quote_end]
                answer = self.provider.entailment(premise=quote, hypothesis=claim.text)
                models.add(f"{answer.usage.model}@{answer.usage.model_version}")
                if answer.label is not EntailmentLabel.ENTAILMENT:
                    verdict = verdict.model_copy(
                        update={"verified": False, "reasons": [RejectReason.NOT_ENTAILED]}
                    )
            verdicts.append(verdict)
        config = "|".join([result.config_hash, self.provider.name, *sorted(models)])
        return VerificationResult(
            verdicts=verdicts,
            verifier_version=f"{result.verifier_version}+entailment",
            config_hash=hashlib.sha256(config.encode("utf-8")).hexdigest(),
        )
