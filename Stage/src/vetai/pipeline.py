"""The clinical query pipeline.

There is no knowledge base or model yet. Without a draft source every question gets an honest
`no_evidence` answer. With one (tests, and later phases), the drafted claims go through the citation
verifier. For each verified claim the answer shows the book's own sentence, not the claim (P1-D8). A writer
may add sentences that touch no dose, species or warning, and each is checked again. The verifier fails
closed: if it errors, hangs or returns something malformed the result is `blocked`, never an answer. Every
stage is audited, and if the audit cannot be written the answer is blocked too. Later phases fill in the
full path:
understand -> retrieve -> synthesise -> verify -> ground -> generate -> re-check.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from pydantic import ValidationError

from vetai.audit import AuditSink, AuditUnavailableError
from vetai.contracts import BlockedReason, BlockedResponse, Claim, NoEvidenceResponse, QueryRequest
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.response import (
    AnswerResponse,
    ClarificationResponse,
    Flag,
    OutOfScopeResponse,
)
from vetai.contracts.verification import Passage, RejectReason, VerificationResult
from vetai.logs import log_event, trace_id_var
from vetai.verify import DeterministicVerifier, Verifier
from vetai.verify.excerpt import book_words, holds_a_dose, warns
from vetai.verify.prepare import prepare
from vetai.verify.recheck import Removed, recheck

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
WRITER_BLOCKED_MESSAGE = "The system could not write an answer to this question. Please try again shortly."
INTERNAL_ERROR_MESSAGE = "Something went wrong, so no answer was given. Please try again shortly."

DEFAULT_VERIFIER_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class Draft:
    """Claims written for a question, and the retrieved passages they may cite."""

    claims: Sequence[Claim]
    passages: Sequence[Passage]
    # source_id -> where the passage comes from; its quote is replaced by the sentence shown.
    citations: Mapping[str, Citation] = field(default_factory=dict)
    confidence: float = 0.0


DraftSource = Callable[[QueryRequest], Draft]
# Writes the answer from verified claims; each sentence ends with markers, [n] for the nth claim.
Writer = Callable[[QueryRequest, Sequence[Claim]], str]


@dataclass(frozen=True)
class Shown:
    """A verified claim and the book's sentence that stands for it in the answer."""

    claim: Claim
    passage: Passage
    text: str


class VerifierUnavailableError(Exception):
    """The verifier gave no usable result. The message names the failure, never claim text."""


def answer_query(
    request: QueryRequest,
    audit: AuditSink,
    trace_id: UUID | None = None,
    *,
    draft_source: DraftSource | None = None,
    writer: Writer | None = None,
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
                {
                    "status": "ok",
                    "sources": [p.source_id for p in draft.passages],
                    "claims": len(draft.claims),
                },
            )
            response = _verified_response(
                request,
                trace_id,
                draft,
                audit,
                writer,
                verifier or DeterministicVerifier(),
                verifier_timeout_s,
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
        with suppress(Exception):  # the audit may be what failed
            audit.record(trace_id, "query_failed", {"reason": BlockedReason.INTERNAL_ERROR.value})
        return BlockedResponse(
            trace_id=trace_id, reason=BlockedReason.INTERNAL_ERROR, message=INTERNAL_ERROR_MESSAGE
        )
    finally:
        trace_id_var.reset(token)


def _verified_response(
    request: QueryRequest,
    trace_id: UUID,
    draft: Draft,
    audit: AuditSink,
    writer: Writer | None,
    verifier: Verifier,
    timeout_s: float,
) -> Response:
    def verify(claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        return run_verifier(verifier, claims, passages, timeout_s)

    try:
        result = verify(draft.claims, draft.passages)
        audit.record(trace_id, "verification", result.audit_payload())
        shown, withheld = _book_sentences(request, draft, result)
        # A dose is not shown if a claim that warns, about the same source, could not be.
        hidden = {w["claim_id"] for w in withheld} | {v.claim_id for v in result.verdicts if not v.verified}
        warning_lost = any(holds_a_dose(s.text) for s in shown) and any(
            c.claim_id in hidden
            and warns(f"{c.text} {c.quote}")
            and set(c.source_ids) & {s.passage.source_id for s in shown}
            for c in draft.claims
        )
        if not shown or warning_lost:
            mode = "warning_withheld" if warning_lost else "nothing_shown"
            audit.record(trace_id, "output_recheck", {"mode": mode, "withheld": withheld})
            return NoEvidenceResponse(trace_id=trace_id, message=NO_VERIFIED_MESSAGE)
        lines: list[str] = []
        order: list[int] = []
        removed: tuple[Removed, ...] = ()
        if writer is not None:
            try:
                text = writer(request, [s.claim for s in shown])
            except Exception as exc:  # noqa: BLE001  whatever the failure, no answer
                audit.record(trace_id, "writer_unavailable", {"error": type(exc).__name__})
                return BlockedResponse(
                    trace_id=trace_id, reason=BlockedReason.MODEL_UNAVAILABLE, message=WRITER_BLOCKED_MESSAGE
                )
            written = recheck(text, [s.text for s in shown], verify)
            removed = written.removed
            if written.text:
                lines, order = [written.text], list(written.cited)
    except VerifierUnavailableError as exc:
        audit.record(trace_id, "verifier_unavailable", {"error": str(exc)})
        log_event(logger, "query_blocked", logging.ERROR, reason="verifier_unavailable", error=str(exc))
        return BlockedResponse(
            trace_id=trace_id, reason=BlockedReason.VERIFIER_UNAVAILABLE, message=VERIFIER_BLOCKED_MESSAGE
        )
    mode = "written" if lines else "quoted"
    # Every claim is shown: what the writer left out may be the warning that matters.
    for i in range(len(shown)):
        if i not in order:
            order.append(i)
            name = " ".join((shown[i].passage.section or "").split())
            # A bracket in a section's name must not read as a marker.
            section = f"{name.replace('[', '(').replace(']', ')')}: " if name else ""
            lines.append(f"- {section}\u201c{shown[i].text}\u201d [{len(order)}]")
    audit.record(
        trace_id,
        "output_recheck",
        {
            "mode": mode,
            "cited_claims": [shown[i].claim.claim_id for i in order],
            "withheld": withheld,
            "removed": [{"sentence": r.sentence, "reasons": [x.value for x in r.reasons]} for r in removed],
        },
    )
    citations = [_citation(draft, shown[i]) for i in order]
    flags = []
    # A sentence replaced by the book's own words loses nothing.
    lost = [r for r in removed if r.reasons != (RejectReason.MUST_BE_QUOTED,)]
    if lost or withheld or not all(v.verified for v in result.verdicts):
        flags.append(Flag.PARTIAL_EVIDENCE)
    if any(c.licence is not LicenceStatus.CLEARED for c in citations):
        flags.append(Flag.UNLICENSED_SOURCES)
    return AnswerResponse(
        trace_id=trace_id,
        answer="\n".join(lines),
        citations=citations,
        confidence=draft.confidence,
        flags=flags,
    )


def _book_sentences(
    request: QueryRequest, draft: Draft, result: VerificationResult
) -> tuple[list[Shown], list[dict[str, str]]]:
    """The sentence to show for each verified claim, each once, and the claims for which none may be shown."""
    passages = {p.source_id: p for p in draft.passages}
    prepared = {source_id: prepare(p) for source_id, p in passages.items()}
    shown: list[Shown] = []
    withheld: list[dict[str, str]] = []
    for claim, verdict in zip(draft.claims, result.verdicts, strict=True):
        if not verdict.verified or verdict.source_id is None:
            continue
        excerpt = book_words(prepared[verdict.source_id], claim, request.species)
        if excerpt.reason is not None:
            withheld.append({"claim_id": claim.claim_id, "reason": excerpt.reason.value})
        elif not any(s.passage.source_id == verdict.source_id and s.text == excerpt.text for s in shown):
            shown.append(Shown(claim, passages[verdict.source_id], excerpt.text))
    return shown, withheld


def _citation(draft: Draft, shown: Shown) -> Citation:
    """The citation of a sentence of the book, quoting exactly what the answer shows."""
    details = draft.citations[shown.passage.source_id].model_dump()
    if details["source_id"] != shown.passage.source_id:
        raise ValueError("the citation details belong to another source")
    details["quote"] = shown.text
    return Citation.model_validate(details)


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
        if verdict.verified and (
            verdict.source_id not in claim.source_ids or verdict.source_id not in retrieved
        ):
            raise VerifierUnavailableError("an accepted verdict names a passage the claim did not cite")
        if verdict.verified and (verdict.quote_start is None or verdict.quote_end is None):
            raise VerifierUnavailableError("an accepted verdict does not say where its quote is")
    return result


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
