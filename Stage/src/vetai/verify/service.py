"""The verifier as the pipeline sees it: an interface, so a test or a later model layer can stand in."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from vetai.contracts import Claim
from vetai.contracts.verification import Passage, VerificationResult, VerifierConfig
from vetai.verify.gate import verify_claims


class Verifier(Protocol):
    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult: ...


class DeterministicVerifier:
    """Verifier v2: the layered checks in `gate.py`, with one fixed config."""

    def __init__(self, config: VerifierConfig | None = None) -> None:
        self.config = config or VerifierConfig()

    def verify(self, claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        return verify_claims(claims, passages, self.config)
