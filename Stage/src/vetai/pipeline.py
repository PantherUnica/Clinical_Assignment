"""The clinical query pipeline.

Phase 0 is a walking skeleton: there is no knowledge, model or verifier yet, so every question gets an
honest `no_evidence` answer. The shape is real: every stage is audited, and if the audit cannot be
written the answer is blocked (fail closed). Later phases replace the middle stage with the real path:
understand -> retrieve -> synthesise -> verify -> ground -> generate -> re-check.
"""

from __future__ import annotations

import logging
import time
from uuid import UUID, uuid4

from vetai.audit import AuditSink, AuditUnavailableError
from vetai.contracts import BlockedReason, BlockedResponse, NoEvidenceResponse, QueryRequest
from vetai.contracts.response import AnswerResponse, ClarificationResponse, OutOfScopeResponse
from vetai.logs import log_event, trace_id_var

logger = logging.getLogger("vetai.pipeline")

Response = AnswerResponse | ClarificationResponse | OutOfScopeResponse | NoEvidenceResponse | BlockedResponse

NO_KNOWLEDGE_MESSAGE = (
    "This question is not covered by our current sources. No knowledge base is loaded in this build, "
    "so nothing can be answered yet."
)
AUDIT_BLOCKED_MESSAGE = (
    "The system could not record this request, so it will not answer. Please try again shortly."
)
INTERNAL_ERROR_MESSAGE = "Something went wrong, so no answer was given. Please try again shortly."


def answer_query(request: QueryRequest, audit: AuditSink, trace_id: UUID | None = None) -> Response:
    trace_id = trace_id or uuid4()
    token = trace_id_var.set(str(trace_id))
    started = time.perf_counter()
    try:
        audit.record(
            trace_id,
            "request_received",
            {"question": request.question, "species": request.species, "case_id": request.case_id},
        )
        audit.record(
            trace_id,
            "knowledge_lookup",
            {"status": "skipped", "reason": "no knowledge base in this build (Phase 0)", "sources": []},
        )
        response: Response = NoEvidenceResponse(trace_id=trace_id, message=NO_KNOWLEDGE_MESSAGE)
        audit.record(trace_id, "response_sent", {"response": response.model_dump(mode="json")})
        log_event(logger, "query_answered", kind=response.kind, duration_ms=_ms(started))
        return response
    except AuditUnavailableError:
        log_event(
            logger, "query_blocked", logging.ERROR, reason="audit_unavailable", duration_ms=_ms(started)
        )
        return BlockedResponse(
            trace_id=trace_id, reason=BlockedReason.AUDIT_UNAVAILABLE, message=AUDIT_BLOCKED_MESSAGE
        )
    except Exception:
        # Deliberately broad: any unexpected failure must give "no answer", never a partial one.
        logger.exception("query_failed")  # the log formatter keeps the exception type only, no text
        return BlockedResponse(
            trace_id=trace_id, reason=BlockedReason.INTERNAL_ERROR, message=INTERNAL_ERROR_MESSAGE
        )
    finally:
        trace_id_var.reset(token)


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
