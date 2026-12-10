"""The clinical query pipeline.

There is no knowledge base or writer yet. Without a draft source every question gets an honest
`no_evidence` answer. With one (tests, and later phases), the drafted claims go through the citation
verifier, which fails closed: a verifier that errors, hangs or returns something malformed gives
`blocked`, never an answer. Every stage is audited, and if the audit cannot be written the answer is
blocked too. Later phases fill in the full path:
understand -> retrieve -> synthesise -> verify -> ground -> generate -> re-check.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from uuid import UUID, uuid4

from pydantic import ValidationError

from vetai.audit import AuditSink, AuditUnavailableError
from vetai.contracts import BlockedReason, BlockedResponse, Claim, NoEvidenceResponse, QueryRequest
from vetai.contracts.response import AnswerResponse, ClarificationResponse, OutOfScopeResponse
from vetai.contracts.verification import Passage, VerificationResult
from vetai.logs import log_event, trace_id_var
from vetai.verify import DeterministicVerifier, Verifier

logger = logging.getLogger("vetai.pipeline")

Response = AnswerResponse | ClarificationResponse | OutOfScopeResponse | NoEvidenceResponse | BlockedResponse

NO_KNOWLEDGE_MESSAGE = (
    "This question is not covered by our current sources. No knowledge base is loaded in this build, "
    "so nothing can be answered yet."
)
NO_VERIFIED_MESSAGE = (
    "Nothing in our sources could be confirmed for this question, so no answer is given rather than "
    "an unsupported one."
)
AUDIT_BLOCKED_MESSAGE = (
    "The system could not record this request, so it will not answer. Please try again shortly."
)
VERIFIER_BLOCKED_MESSAGE = (
    "The system could not check its sources for this question, so it will not answer. "
    "Please try again shortly."
)
NOT_BUILT_MESSAGE = "Answers cannot be written in this build yet, so no answer was given."
INTERNAL_ERROR_MESSAGE = "Something went wrong, so no answer was given. Please try again shortly."

DEFAULT_VERIFIER_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class Draft:
    """Claims written for a question, and the retrieved passages they may cite."""

    claims: Sequence[Claim]
    passages: Sequence[Passage]


DraftSource = Callable[[QueryRequest], Draft]


class VerifierUnavailableError(Exception):
    """The verifier gave no usable result. The message names the failure, never claim text."""


def answer_query(
    request: QueryRequest,
    audit: AuditSink,
    trace_id: UUID | None = None,
    *,
    draft_source: DraftSource | None = None,
    verifier: Verifier | None = None,
    verifier_timeout_s: float = DEFAULT_VERIFIER_TIMEOUT_S,
) -> Response:
    trace_id = trace_id or uuid4()
    token = trace_id_var.set(str(trace_id))
    started = time.perf_counter()
    try:
        audit.record(
            trace_id,
            "request_received",
            {"question": request.question, "species": request.species, "case_id": request.case_id},
        )
        response: Response
        if draft_source is None:
            audit.record(
                trace_id,
                "knowledge_lookup",
                {"status": "skipped", "reason": "no knowledge base in this build", "sources": []},
            )
            response = NoEvidenceResponse(trace_id=trace_id, message=NO_KNOWLEDGE_MESSAGE)
        else:
            draft = draft_source(request)
            audit.record(
                trace_id,
                "knowledge_lookup",
                {"status": "ok", "sources": [p.source_id for p in draft.passages], "claims": len(draft.claims)},
            )
            response = _verified_response(
                trace_id, draft, audit, verifier or DeterministicVerifier(), verifier_timeout_s
            )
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


def _verified_response(
    trace_id: UUID, draft: Draft, audit: AuditSink, verifier: Verifier, timeout_s: float
) -> Response:
    try:
        result = run_verifier(verifier, draft.claims, draft.passages, timeout_s)
    except VerifierUnavailableError as exc:
        audit.record(trace_id, "verifier_unavailable", {"error": str(exc)})
        log_event(logger, "query_blocked", logging.ERROR, reason="verifier_unavailable", error=str(exc))
        return BlockedResponse(
            trace_id=trace_id, reason=BlockedReason.VERIFIER_UNAVAILABLE, message=VERIFIER_BLOCKED_MESSAGE
        )
    audit.record(trace_id, "verification", result.audit_payload())
    if not any(v.verified for v in result.verdicts):
        return NoEvidenceResponse(trace_id=trace_id, message=NO_VERIFIED_MESSAGE)
    # Writing the answer from verified claims, with its sentence re-check, is P1-T06.
    return BlockedResponse(trace_id=trace_id, reason=BlockedReason.INTERNAL_ERROR, message=NOT_BUILT_MESSAGE)


def run_verifier(
    verifier: Verifier, claims: Sequence[Claim], passages: Sequence[Passage], timeout_s: float
) -> VerificationResult:
    """The verifier's result, checked; any error, timeout or malformed result raises."""
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vetai-verifier")
    try:
        raw = pool.submit(verifier.verify, claims, passages).result(timeout=timeout_s)
    except TimeoutError as exc:
        raise VerifierUnavailableError("timeout") from exc
    except Exception as exc:
        raise VerifierUnavailableError(type(exc).__name__) from exc
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if not isinstance(raw, VerificationResult):
        raise VerifierUnavailableError("result is not a VerificationResult")
    try:
        result = VerificationResult.model_validate(raw.model_dump(warnings=False))
    except ValidationError as exc:
        raise VerifierUnavailableError("result fails its contract") from exc
    if [v.claim_id for v in result.verdicts] != [c.claim_id for c in claims]:
        raise VerifierUnavailableError("verdicts do not match the claims")
    retrieved = {p.source_id for p in passages}
    for verdict, claim in zip(result.verdicts, claims, strict=True):
        if verdict.verified and (verdict.source_id not in claim.source_ids or verdict.source_id not in retrieved):
            raise VerifierUnavailableError("an accepted verdict names a passage the claim did not cite")
    return result


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
