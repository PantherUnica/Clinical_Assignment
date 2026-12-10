"""The citation-verification gate. See ground.md in this folder before changing it."""

from vetai.verify.gate import VERIFIER_VERSION, config_hash, verify_claims
from vetai.verify.service import DeterministicVerifier, Verifier

__all__ = ["VERIFIER_VERSION", "DeterministicVerifier", "Verifier", "config_hash", "verify_claims"]
