"""Text normalisation and clinical token extraction, shared by the verifier and (later) ingestion."""

from vetai.text.normalise import NormalisedText, match_key, normalise

__all__ = ["NormalisedText", "match_key", "normalise"]
