"""Built-in providers.

fake       deterministic, offline, for tests. Never used to answer a real question.
deepinfra  placeholder registered as external so the safety gate can be tested; implemented in Phase 3.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence

from vetai.config import Settings
from vetai.models.gateway import (
    EmbeddingResult,
    EntailmentLabel,
    EntailmentResult,
    GenerationRequest,
    GenerationResult,
    ModelUsage,
    register,
)

FAKE_DIMENSIONS = 16


def _tokens(text: str) -> int:
    return len(text.split())


class FakeProvider:
    """Deterministic stand-in: the same input always gives the same output. Records every call."""

    name = "fake"
    is_external = False
    model = "fake-model"
    version = "0"

    def __init__(self) -> None:
        self.calls: list[ModelUsage] = []

    def _usage(self, input_tokens: int, output_tokens: int) -> ModelUsage:
        usage = ModelUsage(
            provider=self.name,
            model=self.model,
            model_version=self.version,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            seconds=0.0,
        )
        self.calls.append(usage)
        return usage

    def generate(self, request: GenerationRequest) -> GenerationResult:
        text = "{}" if request.json_mode else "fake output"
        return GenerationResult(
            text=text, usage=self._usage(_tokens(request.system) + _tokens(request.prompt), 2)
        )

    def embed(self, texts: Sequence[str]) -> EmbeddingResult:
        vectors = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            raw = [b - 127.5 for b in digest[:FAKE_DIMENSIONS]]
            norm = math.sqrt(sum(x * x for x in raw)) or 1.0
            vectors.append([x / norm for x in raw])
        return EmbeddingResult(vectors=vectors, usage=self._usage(sum(_tokens(t) for t in texts), 0))

    def rerank(self, query: str, passages: Sequence[str]) -> tuple[list[float], ModelUsage]:
        words = set(query.lower().split())
        scores = [len(words & set(p.lower().split())) / (len(words) or 1) for p in passages]
        return scores, self._usage(_tokens(query) + sum(_tokens(p) for p in passages), 0)

    def entailment(self, premise: str, hypothesis: str) -> EntailmentResult:
        label = EntailmentLabel.ENTAILMENT if hypothesis in premise else EntailmentLabel.NEUTRAL
        return EntailmentResult(
            label=label, score=1.0, usage=self._usage(_tokens(premise) + _tokens(hypothesis), 0)
        )


class DeepInfraProvider:
    """Outside provider for model comparison only (user decision). Implemented in Phase 3."""

    name = "deepinfra"
    is_external = True

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def generate(self, request: GenerationRequest) -> GenerationResult:
        raise NotImplementedError("DeepInfra arrives in Phase 3, after the user approves sending passages")

    def embed(self, texts: Sequence[str]) -> EmbeddingResult:
        raise NotImplementedError("DeepInfra arrives in Phase 3")

    def rerank(self, query: str, passages: Sequence[str]) -> tuple[list[float], ModelUsage]:
        raise NotImplementedError("DeepInfra arrives in Phase 3")

    def entailment(self, premise: str, hypothesis: str) -> EntailmentResult:
        raise NotImplementedError("DeepInfra arrives in Phase 3")


register("fake", external=False, factory=lambda _settings: FakeProvider())
register("deepinfra", external=True, factory=DeepInfraProvider)
