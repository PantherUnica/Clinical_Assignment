"""FastAPI application.

Endpoints (paths are PRD `PROPOSED`, OQ-8):
  GET  /health                  the process is up
  GET  /ready                   the four databases are reachable as vetai_app and the audit store works
  POST /api/v1/clinical/query   a clinical question; returns one of the QueryResponse kinds
  GET  /chat                    the local chat page (P3-T10.1); /chat/ask and /chat/job/{id} behind it.
                                Answered only for this laptop (127.0.0.1)

HTTP status: 200 for answer, no_evidence, needs_clarification and out_of_scope; 503 for blocked
(fail closed); 413 for an oversized body; 422 for an invalid request.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from vetai import __version__
from vetai import chat as chat_page
from vetai.audit import AuditSink, PostgresAuditSink
from vetai.bundle import BUNDLE
from vetai.config import Database, DbRole, Settings, get_settings
from vetai.contracts import QueryRequest
from vetai.db import connect
from vetai.logs import log_event, trace_id_var
from vetai.pipeline import answer_query

logger = logging.getLogger("vetai.api")

ReadinessCheck = Callable[[], dict[str, bool]]
CHAT_HTML = Path(__file__).parent / "static" / "chat.html"


def database_readiness(settings: Settings) -> ReadinessCheck:
    def check() -> dict[str, bool]:
        status: dict[str, bool] = {}
        for database in Database:
            try:
                with connect(settings, database, DbRole.APP) as conn:
                    conn.execute("SELECT 1")
                status[database.value] = True
            except psycopg.Error:
                status[database.value] = False
        return status

    return check


def _printable(text: str) -> str:
    return text.encode("utf-8", "replace").decode("utf-8")


class BodySizeLimit:
    """Pure ASGI middleware: refuse bodies over the limit without ever holding more than the limit.

    A declared Content-Length over the limit (or not a plain ASCII number) is refused at once. Otherwise
    the body is read chunk by chunk and counted; at the first byte over the limit reading stops and 413
    is returned, so a chunked upload with no Content-Length cannot fill memory (security review item 3).
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                declared = value.decode("latin-1")
                if not (declared.isascii() and declared.isdigit()) or int(declared) > self.max_bytes:
                    await self._too_large(scope, receive, send)
                    return
        if scope.get("method") not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body = message.get("body", b"")
            size += len(body)
            if size > self.max_bytes:
                await self._too_large(scope, receive, send)
                return
            chunks.append(body)
            if not message.get("more_body", False):
                break

        buffered = b"".join(chunks)
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": buffered, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def _too_large(scope: Scope, receive: Receive, send: Send) -> None:
        await JSONResponse({"detail": "request body too large"}, status_code=413)(scope, receive, send)


def create_app(
    settings: Settings | None = None,
    audit: AuditSink | None = None,
    readiness: ReadinessCheck | None = None,
    chat: chat_page.Jobs | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    audit_sink: AuditSink = audit or PostgresAuditSink(settings, BUNDLE)
    ready_check = readiness or database_readiness(settings)
    jobs = chat or chat_page.Jobs(
        lambda r: answer_query(
            r,
            audit_sink,
            draft_source=chat_page.draft_source(
                chat_page.db_search(settings), chat_page.on_kaggle(), chat_page.titles()
            ),
        ).model_dump(mode="json")
    )

    app = FastAPI(
        title="VetAI clinical decision support (Stage build)",
        version=__version__,
        docs_url="/docs" if settings.environment != "production" else None,
        openapi_url="/openapi.json" if settings.environment != "production" else None,
        redoc_url=None,
    )
    app.add_middleware(BodySizeLimit, max_bytes=settings.max_request_bytes)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default echoes the submitted input back, which reflects clinical text and crashes on
        # text that cannot be encoded. Return only where and why validation failed.
        errors = [
            {
                "loc": [str(part) for part in error.get("loc", ())],
                "msg": _printable(str(error.get("msg", ""))),
                "type": _printable(str(error.get("type", ""))),
            }
            for error in exc.errors()
        ]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/ready")
    def ready() -> JSONResponse:
        databases = ready_check()
        ok = all(databases.values())
        return JSONResponse({"ready": ok, "databases": databases}, status_code=200 if ok else 503)

    @app.post("/api/v1/clinical/query")
    def clinical_query(request: QueryRequest) -> JSONResponse:
        if len(request.question) > settings.max_question_chars:
            return JSONResponse({"detail": "question too long"}, status_code=422)
        response = answer_query(request, audit_sink)
        status_code = 503 if response.kind == "blocked" else 200
        token = trace_id_var.set(str(response.trace_id))
        try:
            log_event(logger, "http_query", kind=response.kind, status_code=status_code)
        finally:
            trace_id_var.reset(token)
        return JSONResponse(response.model_dump(mode="json"), status_code=status_code)

    def this_laptop(request: Request) -> None:
        if request.client is None or request.client.host not in {"127.0.0.1", "::1"}:
            raise HTTPException(403)

    @app.get("/chat", response_class=HTMLResponse)
    def chat_html(request: Request) -> str:
        this_laptop(request)
        return CHAT_HTML.read_text(encoding="utf-8")

    @app.post("/chat/ask")
    def chat_ask(request: Request, query: QueryRequest) -> dict[str, str]:
        this_laptop(request)
        if len(query.question) > settings.max_question_chars:
            raise HTTPException(422, "question too long")
        return {"job": jobs.start(query)}

    @app.get("/chat/job/{job}")
    def chat_job(request: Request, job: str) -> dict[str, object]:
        this_laptop(request)
        if (found := jobs.get(job)) is None:
            raise HTTPException(404)
        return {"status": found.status, "response": found.response}

    return app
