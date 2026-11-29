"""Model gateway (ADR-006). Every model call goes through here, so it can be swapped, recorded and gated."""

from vetai.models.gateway import (
    EmbeddingResult,
    EntailmentLabel,
    EntailmentResult,
    ExternalProviderDisabledError,
    GenerationRequest,
    GenerationResult,
    ModelProvider,
    ModelUsage,
    UnknownProviderError,
    build_provider,
)

__all__ = [
    "EmbeddingResult",
    "EntailmentLabel",
    "EntailmentResult",
    "ExternalProviderDisabledError",
    "GenerationRequest",
    "GenerationResult",
    "ModelProvider",
    "ModelUsage",
    "UnknownProviderError",
    "build_provider",
]
