"""Model gateway gating and log redaction."""

from __future__ import annotations

import io
import json
import logging

import pytest

from tests.unit.test_config import make
from vetai import logs
from vetai.models import (
    ExternalProviderDisabledError,
    GenerationRequest,
    UnknownProviderError,
    build_provider,
)
from vetai.models.gateway import ModelProvider, registered

pytestmark = pytest.mark.unit


# --- model gateway ----------------------------------------------------------------------------


def test_fake_provider_is_deterministic_and_records_usage() -> None:
    provider = build_provider("fake", make())
    assert isinstance(provider, ModelProvider)
    first = provider.embed(["feline kidney disease"]).vectors
    assert first == provider.embed(["feline kidney disease"]).vectors
    provider.generate(GenerationRequest(system="s", prompt="p"))
    assert len(provider.calls) == 3  # type: ignore[attr-defined]  # two embeds and one generate


@pytest.mark.safety
def test_external_provider_cannot_be_built_while_disabled() -> None:
    with pytest.raises(ExternalProviderDisabledError):
        build_provider("deepinfra", make(allow_external_providers=False))
    assert registered()["deepinfra"] is True  # providers register on the first build


def test_external_provider_builds_only_when_enabled() -> None:
    provider = build_provider("deepinfra", make(allow_external_providers=True))
    assert provider.is_external is True
    with pytest.raises(NotImplementedError):
        provider.generate(GenerationRequest(system="s", prompt="p"))


def test_unknown_provider_is_an_error() -> None:
    with pytest.raises(UnknownProviderError):
        build_provider("gpt-anything", make())


# --- logs -------------------------------------------------------------------------------------


def _capture() -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logs.JsonFormatter())
    logger = logging.getLogger("vetai.test.capture")
    logger.handlers[:] = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger, stream


@pytest.mark.safety
def test_patient_text_never_reaches_logs() -> None:
    logger, stream = _capture()
    planted = "Bella, 7y spayed cat, owner Mrs Smith, creatinine 310"
    logs.log_event(logger, "query_received", question=planted, patient=planted, stage="intake")
    line = json.loads(stream.getvalue())
    assert planted not in stream.getvalue()
    assert line["question"] == logs.REDACTED and line["patient"] == logs.REDACTED
    assert line["stage"] == "intake"


@pytest.mark.safety
def test_secret_in_message_or_safe_field_is_masked() -> None:
    logger, stream = _capture()
    key = "sk-" + "Q9x" * 10
    logs.log_event(logger, f"calling provider with {key}", reason=f"password={key}")
    assert key not in stream.getvalue()


def test_trace_id_is_attached() -> None:
    logger, stream = _capture()
    token = logs.trace_id_var.set("trace-123")
    try:
        logs.log_event(logger, "stage_done", stage="retrieval", duration_ms=4)
    finally:
        logs.trace_id_var.reset(token)
    assert json.loads(stream.getvalue())["trace_id"] == "trace-123"


def test_exception_message_is_not_logged() -> None:
    logger, stream = _capture()
    try:
        raise ValueError("question text: my cat Bella")
    except ValueError:
        logger.exception("stage_failed")
    out = stream.getvalue()
    assert "Bella" not in out and json.loads(out)["error_type"] == "ValueError"
