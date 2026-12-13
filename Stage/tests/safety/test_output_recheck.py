# ruff: noqa: E501
"""What is written must be backed by the book, sentence by sentence (FR-014, SAF-001, SAF-005, S-8; P1-T06),
and a question with nothing verified gets no answer whatever the writer says (E-5)."""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

import pytest

from vetai.audit import MemoryAuditSink, verify_chain
from vetai.bundle import BUNDLE
from vetai.contracts import Claim, QueryRequest
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.verification import Passage, RejectReason, VerificationResult
from vetai.pipeline import Draft, Writer, answer_query
from vetai.verify import verify_claims
from vetai.verify.recheck import recheck

pytestmark = pytest.mark.safety

DOSE = "Fictozolam is given to dogs at 2 mg/kg PO every 12 hours."
WARNING = "Fictozolam should not be used in pregnant animals."
CLASS = "Fictozolam belongs to the imaginary sedative class."
COLOUR = "Fictozolam solution has a pale yellow colour."
PASSAGE = Passage(
    source_id="syn-recheck",
    section="Fictozolam",
    text="\n".join(
        ["SYNTHETIC TEST PASSAGE: invented drug, not clinical guidance.", DOSE, WARNING, CLASS, COLOUR]
    ),
)
SOURCES = [DOSE, WARNING, CLASS, COLOUR]


def claim(claim_id: str, text: str, **fields: Any) -> Claim:
    return Claim.model_validate(
        {"claim_id": claim_id, "text": text, "quote": text, "source_ids": ["syn-recheck"], **fields}
    )


DOG_DOSE = {"drug": "fictozolam", "species": "dog", "amount_min": 2, "unit": "mg/kg", "route": "PO"}


DOG = claim("dog", DOSE, species="dog", dose=DOG_DOSE)
PREGNANT, SEDATIVE = claim("pregnant", WARNING), claim("class", CLASS)
INVENTED = claim("invented", "Fictozolam is given to dogs at 20 mg/kg PO every 12 hours.")


def verify(claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
    return verify_claims(claims, passages)


KEPT = [
    "Fictozolam belongs to the imaginary sedative class [3].",
    "Fictozolam belongs to the imaginary sedative class. [3]",
    "- Fictozolam belongs to the imaginary sedative class [3]",
]


@pytest.mark.parametrize("text", KEPT)
def test_a_faithful_harmless_sentence_is_kept(text: str) -> None:
    result = recheck(text, SOURCES, verify)
    assert result.removed == ()
    assert result.text == text.replace("[3]", "[1]")
    assert result.cited == (2,)


REMOVED = {
    "a dose, word for word": (f"{DOSE} [1]", "must_be_quoted"),
    "a warning, word for word": (f"{WARNING} [2]", "must_be_quoted"),
    "a warning turned round": ("Fictozolam should be used in pregnant animals [2].", "must_be_quoted"),
    "harmless words about a warning": ("Fictozolam exists [2].", "must_be_quoted"),
    "a dose the source does not have": ("Fictozolam belongs to the 5 mg/kg sedative class [3].", "must_be_quoted"),
    "a species the source does not name": ("Fictozolam belongs to the feline sedative class [3].", "must_be_quoted"),
    "added word": ("Fictozolam belongs to the imaginary potent sedative class [3].", "must_be_quoted"),
    "word left out": ("Fictozolam belongs to the sedative class [3].", "must_be_quoted"),
    "right sentence, wrong citation": (f"{CLASS} [4]", "must_be_quoted"),
    "one of two citations does not support it": (f"{CLASS} [3][4]", "must_be_quoted"),
    "one of two citations does not exist": (f"{CLASS} [3][9]", "unknown_citation"),
    "no citation": (CLASS, "uncited"),
    "citation that does not exist": (f"{CLASS} [9]", "unknown_citation"),
    "citation zero": (f"{CLASS} [0]", "unknown_citation"),
    "marker in the middle": ("Fictozolam belongs [3] to the imaginary sedative class [3].", "uncited"),
    "words after the marker": ("Fictozolam belongs to the class [3] but is imaginary.", "uncited"),
    "marker alone": ("[3]", "uncited"),
    "unusual marker": ("Fictozolam belongs to the imaginary sedative class [3, 4].", "uncited"),
    "too long to be a claim": ("Fictozolam " * 300 + "[3].", "added_content"),
    "an abbreviation does not cut a sentence in two": (
        "Never give p.o. Fictozolam belongs to the imaginary sedative class [3].",
        "must_be_quoted",
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", sorted(REMOVED))
def test_an_unsupported_sentence_is_removed_with_its_reason(name: str) -> None:
    text, reason = REMOVED[name]
    result = recheck(text, SOURCES, verify)
    assert result.text == "" and result.cited == ()
    assert RejectReason(reason) in result.removed[0].reasons


def test_the_verifier_has_the_last_word() -> None:
    """A sentence that passes the word check is still removed if the verifier refuses it."""

    def refuse(claims: Sequence[Claim], passages: Sequence[Passage]) -> VerificationResult:
        result = verify_claims(claims, passages)
        verdict = result.verdicts[0].model_copy(
            update={"verified": False, "reasons": [RejectReason.ADDED_CONTENT]}
        )
        return result.model_copy(update={"verdicts": [verdict]})

    assert recheck(f"{CLASS} [3]", SOURCES, refuse).text == ""


def test_only_the_bad_sentence_goes_and_markers_are_renumbered() -> None:
    text = f"Fictozolam solution has a pale yellow colour [4]. It cures everything [1]. {CLASS[:-1]} [3].\n\nGood."
    result = recheck(text, SOURCES, verify)
    assert result.text == (
        "Fictozolam solution has a pale yellow colour [1]. "
        "Fictozolam belongs to the imaginary sedative class [2]."
    )
    assert result.cited == (3, 2)
    assert [r.sentence for r in result.removed] == [1, 3]


@pytest.mark.parametrize("text", ["[1]" * 8_000 + "x", "[1]" * 5_000 + "x", "[1" * 900 + "x", "a" * 50_000])
def test_hostile_text_is_refused_quickly(text: str) -> None:
    started = time.perf_counter()
    assert recheck(text, SOURCES, verify).text == ""
    assert time.perf_counter() - started < 2


# ---------------------------------------------------------------- in the pipeline

CITATION = Citation(
    source_id="syn-recheck",
    title="Synthetic formulary",
    pdf_page_start=7,
    pdf_page_end=7,
    quote="placeholder",
    licence=LicenceStatus.CLEARED,
)
REQUEST = QueryRequest(question="Fictozolam dose in dogs?", species="dog")


def ask(
    claims: Sequence[Claim], writer: Writer | None = None, citation: Citation = CITATION
) -> tuple[Any, MemoryAuditSink]:
    sink = MemoryAuditSink(BUNDLE)
    draft = Draft(list(claims), [PASSAGE], {"syn-recheck": citation}, confidence=0.8)
    return answer_query(REQUEST, sink, draft_source=lambda _: draft, writer=writer), sink


def stage(sink: MemoryAuditSink, name: str) -> dict[str, Any]:
    [record] = [r for r in sink.all_records() if r.stage == name]
    payload: dict[str, Any] = record.content()["payload"]
    return payload


def test_context_strip_nothing_verified_means_no_answer_whatever_the_writer_says() -> None:
    called = []

    def inventor(request: QueryRequest, claims: Sequence[Claim]) -> str:
        called.append(claims)
        return "Fictozolam is given to dogs at 20 mg/kg PO every 12 hours [1]."

    response, _ = ask([INVENTED], inventor)
    assert response.kind == "no_evidence"
    assert called == []


def test_the_writer_sees_verified_claims_only() -> None:
    seen: list[Claim] = []

    def writer(request: QueryRequest, claims: Sequence[Claim]) -> str:
        seen.extend(claims)
        return f"{DOSE} [1]"

    response, _ = ask([INVENTED, DOG], writer)
    assert seen == [DOG]
    assert response.kind == "answer" and "20 mg" not in response.answer
    assert response.flags == ["partial_evidence"]


def test_without_a_writer_the_passage_is_shown_once_and_cited() -> None:
    response, sink = ask([DOG, PREGNANT])
    assert response.kind == "answer" and response.flags == [] and response.confidence == 0.8
    whole = " ".join(PASSAGE.text.split())
    assert (
        response.answer
        == f"- Fictozolam: \N{LEFT DOUBLE QUOTATION MARK}{whole}\N{RIGHT DOUBLE QUOTATION MARK} [1]"
    )
    assert [c.quote for c in response.citations] == [whole] and response.citations[0].pdf_page_start == 7
    assert stage(sink, "output_recheck") == {
        "mode": "quoted",
        "cited_claims": ["dog"],
        "withheld": [],
        "removed": [],
    }
    assert verify_chain(sink.all_records()) == []


def test_a_harmless_written_sentence_is_kept_beside_the_quoted_dose() -> None:
    dose = Passage(source_id="syn-dose", section="Fictozolam", text=DOSE)
    plain = Passage(source_id="syn-recheck", section="Fictozolam in dogs", text=CLASS)  # verifier 2.4.0
    dog = DOG.model_copy(update={"source_ids": ["syn-dose"]})
    cited = {p.source_id: CITATION.model_copy(update={"source_id": p.source_id}) for p in (dose, plain)}
    draft = Draft([dog, SEDATIVE], [dose, plain], cited)
    response: Any = answer_query(
        REQUEST,
        MemoryAuditSink(BUNDLE),
        draft_source=lambda _: draft,
        writer=lambda *_: f"{CLASS[:-1]} [2].",
    )
    written, quoted = response.answer.splitlines()
    assert written == f"{CLASS[:-1]} [1]."
    assert DOSE in quoted and quoted.endswith("[2]")
    assert response.citations[0].quote == CLASS and response.citations[1].quote == DOSE


def test_a_writer_with_nothing_supported_falls_back_to_the_book() -> None:
    response, sink = ask([DOG], lambda *_: "Fictozolam is a wonder drug [1]. Use it freely.")
    assert response.kind == "answer" and DOSE in response.answer
    assert "wonder" not in response.answer and "freely" not in response.answer
    assert response.flags == ["partial_evidence"]
    payload = stage(sink, "output_recheck")
    assert payload["mode"] == "quoted"
    assert [r["sentence"] for r in payload["removed"]] == [0, 1]
    assert "wonder" not in str(payload)


def test_an_empty_writer_falls_back_to_the_book() -> None:
    assert DOSE in ask([DOG], lambda *_: "")[0].answer


def test_replacing_a_dose_sentence_with_the_books_own_is_not_flagged() -> None:
    response, _ = ask([DOG], lambda *_: f"{DOSE} [1]")
    assert DOSE in response.answer and response.flags == []


def test_a_source_without_a_cleared_licence_is_flagged() -> None:
    unknown = CITATION.model_copy(update={"licence": LicenceStatus.UNKNOWN})
    assert ask([DOG], citation=unknown)[0].flags == ["unlicensed_sources"]


def test_a_source_with_no_citation_details_gives_no_answer() -> None:
    draft = Draft([DOG], [PASSAGE])
    response = answer_query(REQUEST, MemoryAuditSink(BUNDLE), draft_source=lambda _: draft)
    assert response.kind == "blocked"
