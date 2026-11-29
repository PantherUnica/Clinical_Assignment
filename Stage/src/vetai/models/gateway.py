"""The model gateway interface and provider registry.

Four jobs: generate text, embed text, re-rank passages, and check entailment (does a passage support a
claim). A provider implements some or all of them. Every call returns a ModelUsage record so the audit
and cost reports know exactly which model and version produced what.

Outside providers (anything that sends text off this machine) cannot even be constructed unless
VETAI_ALLOW_EXTERNAL_PROVIDERS=true (ground_rules.md section 3). Phase 0 ships only the fake provider;
real local and outside providers arrive in Phase 3.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import Field

from vetai.config import Settings
from vetai.contracts.common import Strict


class ModelUsage(Strict):
    provider: str
    model: str
    model_version: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    seconds: float = Field(ge=0.0)


class GenerationRequest(Strict):
    system: str
    prompt: str = Field(min_length=1)
    json_mode: bool = False
    max_tokens: int = Field(default=2_000, ge=1, le=32_000)


class GenerationResult(Strict):
    text: str
    usage: ModelUsage


class EmbeddingResult(Strict):
    vectors: list[list[float]]
    usage: ModelUsage


class EntailmentLabel(StrEnum):
    ENTAILMENT = "entailment"
    NEUTRAL = "neutral"
    CONTRADICTION = "contradiction"


class EntailmentResult(Strict):
    label: EntailmentLabel
    score: float = Field(ge=0.0, le=1.0)
    usage: ModelUsage


@runtime_checkable
class ModelProvider(Protocol):
    """What every provider exposes. A provider that cannot do a job raises NotImplementedError."""

    name: str
    is_external: bool

    def generate(self, request: GenerationRequest) -> GenerationResult: ...

    def embed(self, texts: Sequence[str]) -> EmbeddingResult: ...

    def rerank(self, query: str, passages: Sequence[str]) -> tuple[list[float], ModelUsage]: ...

    def entailment(self, premise: str, hypothesis: str) -> EntailmentResult: ...


class ExternalProviderDisabledError(RuntimeError):
    """Raised when code asks for an outside provider while they are switched off."""


class UnknownProviderError(ValueError):
    pass


ProviderFactory = Callable[[Settings], ModelProvider]

# name -> (sends data off this machine?, factory). Filled by provider modules at import time.
_REGISTRY: dict[str, tuple[bool, ProviderFactory]] = {}


def register(name: str, *, external: bool, factory: ProviderFactory) -> None:
    if name in _REGISTRY:
        raise ValueError(f"provider {name!r} registered twice")
    _REGISTRY[name] = (external, factory)


def registered() -> dict[str, bool]:
    """Provider name -> whether it is external."""
    return {name: external for name, (external, _) in _REGISTRY.items()}


def build_provider(name: str, settings: Settings) -> ModelProvider:
    """Build a provider by name, refusing outside providers unless explicitly allowed."""
    from vetai.models import providers  # noqa: F401  registers the built-in providers

    if name not in _REGISTRY:
        raise UnknownProviderError(f"unknown model provider {name!r}; known: {sorted(_REGISTRY)}")
    external, factory = _REGISTRY[name]
    if external and not settings.allow_external_providers:
        raise ExternalProviderDisabledError(
            f"provider {name!r} sends data off this machine and VETAI_ALLOW_EXTERNAL_PROVIDERS is false"
        )
    provider = factory(settings)
    if provider.is_external != external:
        raise RuntimeError(f"provider {name!r} misreports whether it is external")
    return provider
