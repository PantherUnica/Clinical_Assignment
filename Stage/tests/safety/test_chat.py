"""The chat page (P3-T10.1): only verified claims reach it, each with its book page; only this laptop asks."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.unit.test_config import make
from vetai import chat
from vetai.api import create_app
from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.contracts import QueryRequest, Species
from vetai.pipeline import answer_query
from vetai.retrieval.fulltext import Found

pytestmark = pytest.mark.safety

DOG_DOSE = "Dogs: fictimab 5 mg/kg orally once daily."
REST = "Fictitis in dogs is treated with rest."


def found(body: str) -> Found:
    return Found("book-a:000001", "book-a", "Fictitis", body, 12, 13, True, 1.0)


def ask(body: str, raw: str, species: Species | None = Species.DOG) -> dict[str, object]:
    source = chat.draft_source(lambda _q, _s: [found(body)], lambda _m: raw, {"book-a": "Book A"})
    request = QueryRequest(question="How is fictitis treated?", species=species)
    return answer_query(request, MemoryAuditSink(BUNDLE), draft_source=source).model_dump(mode="json")


def reply(text: str, quote: str) -> str:
    return json.dumps(
        {"answerable": True, "claims": [{"text": text, "quote": quote, "passage": 1}], "conflict": None}
    )


def test_a_verified_claim_is_shown_with_its_book_and_page() -> None:
    out = ask(REST, reply(REST, REST))
    assert out["kind"] == "answer"
    (cited,) = out["citations"]  # type: ignore[misc]
    assert (cited["title"], cited["pdf_page_start"], cited["quote"]) == ("Book A", 12, REST)


def test_a_made_up_claim_never_reaches_the_page() -> None:
    out = ask(
        REST, reply("Fictitis in dogs is treated with surgery.", "Fictitis in dogs is treated with surgery.")
    )
    assert out["kind"] == "no_evidence"
    assert "surgery" not in json.dumps(out)


def test_a_broken_reply_gives_no_answer() -> None:
    assert ask(REST, "Sure! Rest is best.")["kind"] == "no_evidence"


def test_no_dose_is_shown_for_another_species() -> None:
    out = ask(DOG_DOSE, reply(DOG_DOSE, DOG_DOSE), species=Species.CAT)
    assert "5 mg/kg" not in json.dumps(out)


def test_no_dose_is_shown_without_a_species() -> None:
    out = ask(DOG_DOSE, reply(DOG_DOSE, DOG_DOSE), species=None)
    assert "5 mg/kg" not in json.dumps(out)


def test_kaggle_answering_an_older_question_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "answers.jsonl").write_text(json.dumps({"id": "old", "raw": "{}"}), encoding="utf-8")
    for name in ("put_dataset", "push"):
        monkeypatch.setattr(chat.kaggle, name, lambda *a, **k: None)
    monkeypatch.setattr(chat.kaggle, "dataset_ready", lambda _n: True)
    monkeypatch.setattr(chat.kaggle, "status", lambda _k: "COMPLETE")
    monkeypatch.setattr(chat.kaggle, "output", lambda _k: tmp_path)
    monkeypatch.setattr(chat.time, "sleep", lambda _s: None)
    with pytest.raises(RuntimeError, match="older question"):
        chat.on_kaggle("some/model")([{"role": "user", "content": "q"}])


def client(host: str) -> TestClient:
    jobs = chat.Jobs(lambda r: ask(REST, reply(REST, REST), r.species))
    app = create_app(make(), audit=MemoryAuditSink(BUNDLE), readiness=dict, chat=jobs)
    return TestClient(app, client=(host, 50000))


def test_the_page_answers_only_this_laptop() -> None:
    for path in ("/chat", "/chat/job/x"):
        assert client("192.168.1.5").get(path).status_code == 403
    assert client("192.168.1.5").post("/chat/ask", json={"question": "Fictitis?"}).status_code == 403


def test_a_question_asked_on_the_page_comes_back_verified() -> None:
    web = client("127.0.0.1")
    assert "<form" in web.get("/chat").text
    job = web.post("/chat/ask", json={"question": "How is fictitis treated?", "species": "dog"}).json()["job"]
    for _ in range(50):
        state = web.get(f"/chat/job/{job}").json()
        if state["status"] == "done":
            break
        time.sleep(0.05)
    assert state["response"]["kind"] == "answer"
    assert web.get("/chat/job/unknown").status_code == 404
