"""The local chat page's answers (P3-T10.1, P3-D10): search here, write on Kaggle, verify here.

The model only drafts claims. The pipeline's verifier decides what the vet sees, exactly as for any answer.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from vetai import kaggle
from vetai.config import Database, DbRole, Settings
from vetai.contracts import QueryRequest, Species
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.verification import Passage
from vetai.db import connect
from vetai.generation import MalformedReplyError, build_prompt, read_reply
from vetai.graph import find
from vetai.knowledge.corpus import REGISTER
from vetai.models.embedding import Embedder
from vetai.pipeline import Draft, DraftSource
from vetai.retrieval.fulltext import Found

MODEL = "google/gemma-4-E4B-it"  # the bake-off's better base model (P3-D9)
DATASET = "vetai-chat"
KERNEL = "vetai-chat-gemma"

Search = Callable[[str, Species | None], list[Found]]
Run = Callable[[list[dict[str, str]]], str]  # chat messages -> the model's raw reply


def draft_source(search: Search, run: Run, titles: Mapping[str, str]) -> DraftSource:
    def draft(request: QueryRequest) -> Draft:
        found = search(request.question, request.species)
        passages = [Passage(source_id=f.passage_id, text=f.body, section=f.section) for f in found]
        if not passages:
            return Draft([], [])
        raw = run(build_prompt(request.question, request.species, passages))
        try:
            claims = read_reply(raw, passages, request.species).claims
        except MalformedReplyError:
            claims = []  # a half-read reply could drop the warning that matters: nothing is shown
        citations = {
            f.passage_id: Citation(
                source_id=f.passage_id,
                title=titles.get(f.source_id, f.source_id)[:300],
                section=(f.section or None) and f.section[:300],
                pdf_page_start=f.page_start,
                pdf_page_end=f.page_end,
                quote=f.body[:4000],  # replaced by the words actually shown
                licence=LicenceStatus.NOT_CLEARED,  # LIC-1
            )
            for f in found
        }
        return Draft(claims, passages, citations)

    return draft


def on_kaggle(model: str = MODEL) -> Run:
    """One question, one private Kaggle run. Minutes, not seconds: the model loads each time."""

    def run(messages: list[dict[str, str]]) -> str:
        job = uuid4().hex
        kaggle.put_dataset(DATASET, [json.dumps({"id": job, "messages": messages})], f"chat {job}")
        kaggle.wait(lambda: kaggle.dataset_ready(DATASET), 600)
        kaggle.push(model, DATASET, KERNEL)
        time.sleep(30)  # so the status read is the new run's
        kaggle.wait(lambda: kaggle.status(KERNEL) not in {"QUEUED", "RUNNING", "UNKNOWN"}, 3 * 3600, 30)
        if (state := kaggle.status(KERNEL)) != "COMPLETE":
            raise RuntimeError(f"the Kaggle run ended {state}")
        lines = (kaggle.output(KERNEL) / "answers.jsonl").read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines]
        if [r["id"] for r in rows] != [job]:
            raise RuntimeError("Kaggle answered an older question")  # it read a stale dataset version
        return str(rows[0]["raw"])

    return run


@dataclass
class Job:
    status: str = "waiting"  # waiting -> working -> done
    response: dict[str, Any] | None = None


@dataclass
class Jobs:
    """Questions answered one at a time in the background: Kaggle gives one GPU session."""

    answer: Callable[[QueryRequest], Mapping[str, Any]]
    _jobs: dict[str, Job] = field(default_factory=dict)
    _one_at_a_time: threading.Lock = field(default_factory=threading.Lock)

    def start(self, request: QueryRequest) -> str:
        job = uuid4().hex
        self._jobs[job] = Job()
        threading.Thread(target=self._run, args=(job, request), daemon=True).start()
        return job

    def get(self, job: str) -> Job | None:
        return self._jobs.get(job)

    def _run(self, job: str, request: QueryRequest) -> None:
        with self._one_at_a_time:
            self._jobs[job].status = "working"
            self._jobs[job] = Job("done", dict(self.answer(request)))


def db_search(settings: Settings) -> Search:
    """The product's own search (P2-D7). The embedding model loads on the first question, not at start."""
    embedder: list[Embedder] = []

    def search(question: str, species: Species | None) -> list[Found]:
        if not embedder:
            embedder.append(Embedder())
        with connect(settings, Database.KNOWLEDGE, DbRole.APP) as conn:
            return find(conn, question, embedder[0].question(question), species=species).passages

    return search


def titles() -> dict[str, str]:
    return {b["book_id"]: b["title"] for b in json.loads(REGISTER.read_text(encoding="utf-8"))}
