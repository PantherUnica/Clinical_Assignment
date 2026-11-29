"""Structured JSON logs with redaction (NFR-006, Security class C7: no patient data in logs or metrics).

Logs are for operating the system, not for clinical records (that is the audit store). So:
  - only allow-listed field names keep their value; anything else is replaced by "[redacted]";
  - message text is scanned and secret-looking strings are masked;
  - every line carries the trace ID of the query it belongs to.

Usage:  log_event(logger, "stage_done", stage="retrieval", duration_ms=12)
"""

from __future__ import annotations

import contextvars
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

trace_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("trace_id", default=None)

SAFE_FIELDS = frozenset(
    {
        "stage",
        "status",
        "kind",
        "reason",
        "duration_ms",
        "count",
        "error_type",
        "method",
        "path",
        "status_code",
        "database",
        "provider",
        "model",
        "model_version",
        "version",
        "flags",
        "phase",
    }
)
REDACTED = "[redacted]"
_SECRET_RE = re.compile(
    r"(sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}"
    r"|AKIA[0-9A-Z]{16}|(?i:password|passwd|pwd)\s*[=:]\s*\S+)"
)


def scrub(text: str) -> str:
    """Mask anything that looks like a secret."""
    return _SECRET_RE.sub(REDACTED, text)


# Values of allow-listed fields must look like identifiers, codes or numbers, never free text. A
# sentence (for example question text placed under `reason`) is redacted (security review item 9).
_SAFE_VALUE = re.compile(r"^[A-Za-z0-9_.:/\-]{1,64}$")
# The envelope written by the formatter itself; a field may never overwrite these.
RESERVED = frozenset({"time", "level", "logger", "event", "trace_id"})
MAX_EVENT_CHARS = 200


def _safe_text(value: str) -> str:
    return value if _SAFE_VALUE.match(value) else REDACTED


def safe_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """Keep allow-listed fields whose values are tokens or numbers; redact everything else."""
    out: dict[str, Any] = {}
    for key, value in fields.items():
        if key in RESERVED:
            continue
        if key not in SAFE_FIELDS:
            out[key] = REDACTED
        elif isinstance(value, bool) or value is None or isinstance(value, (int, float)):
            out[key] = value
        elif isinstance(value, str):
            out[key] = _safe_text(value)
        elif isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
            out[key] = [_safe_text(v) for v in value]
        else:
            out[key] = REDACTED
    return out


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        message = scrub(record.getMessage())
        if not record.name.startswith("vetai"):
            # Third-party messages (uvicorn, psycopg) are kept short; ours are fixed event names.
            message = message[:MAX_EVENT_CHARS]
        payload: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": message,
            "trace_id": trace_id_var.get(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(safe_fields(fields))
        if record.exc_info and record.exc_info[0] is not None:
            # Exception type only: messages and tracebacks can carry question text or values.
            payload["error_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure(level: str = "INFO") -> None:
    """Send every logger (ours, uvicorn, psycopg, anything else) through the redacting formatter."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for name in ("vetai", "uvicorn", "uvicorn.error", "uvicorn.access", "psycopg", "fastapi"):
        named = logging.getLogger(name)
        named.handlers[:] = []
        named.propagate = True
    # Access lines carry client addresses and paths; not needed for operating the service.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields: Any) -> None:
    logger.log(level, event, extra={"fields": fields})
