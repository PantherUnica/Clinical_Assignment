"""The citation-verification gate. See ground.md in this folder before changing it."""

from vetai.verify.gate import VERIFIER_VERSION, config_hash, verify_claims

__all__ = ["VERIFIER_VERSION", "config_hash", "verify_claims"]
