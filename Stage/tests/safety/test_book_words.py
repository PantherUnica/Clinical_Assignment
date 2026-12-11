"""The vet reads the book's own passage, never a rewording, for anything that could do harm (P1-D8).

Every claim below is wrong, and each one got past the verifier in the independent review of 2026-12-10.
Whatever the verifier thinks of it, the answer must show the book's words with what turns them round
("withhold", "not", the other species, the other drug), or show nothing.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

import pytest

from vetai.audit import MemoryAuditSink
from vetai.bundle import BUNDLE
from vetai.contracts import Claim, QueryRequest
from vetai.contracts.evidence import Citation, LicenceStatus
from vetai.contracts.verification import Passage
from vetai.pipeline import Draft, Writer, answer_query

pytestmark = pytest.mark.safety

F = "Fictozolam"


def claim(claim_id: str, quote: str, said: str) -> Claim:
    """A claim; one that gives a dose carries it in its fields too, as every dose claim must."""
    fields: dict[str, Any] = {}
    if m := re.search(r"([\d.]+) mg/kg PO", said):
        species = "cat" if "cat" in said.lower() else "dog"
        dose = {"drug": F, "species": species, "amount_min": m[1], "unit": "mg/kg", "route": "PO"}
        fields = {"species": species, "dose": dose}
    return Claim.model_validate(
        {"claim_id": claim_id, "text": said, "quote": quote, "source_ids": ["syn"], **fields}
    )


def ask(
    text: str,
    *claims: tuple[str, str],
    section: str | None = None,
    species: str | None = "dog",
    writer: Writer | None = None,
) -> tuple[Any, MemoryAuditSink]:
    """The response to claims given as (quote, claim text) about one synthetic passage."""
    sink = MemoryAuditSink(BUNDLE)
    citation = Citation(
        source_id="syn",
        title="Synthetic formulary",
        pdf_page_start=1,
        pdf_page_end=1,
        quote="placeholder",
        licence=LicenceStatus.CLEARED,
    )
    draft = Draft(
        [claim(f"c{n}", quote, said) for n, (quote, said) in enumerate(claims)],
        [Passage(source_id="syn", text=text, section=section)],
        {"syn": citation},
    )
    request = QueryRequest(question="What is the dose of fictozolam?", species=species)
    return answer_query(request, sink, draft_source=lambda _: draft, writer=writer), sink


# (passage, quote or None for all of it, wrong claim, section, what the answer must show)
WRONG: dict[str, tuple[str, str | None, str, str | None, str]] = {
    "fraction": ("Dogs: ½ mg/kg PO.", None, "Dogs: 2 mg/kg PO.", None, "½ mg/kg"),
    "quarter": ("Dogs: 1/4 mg/kg PO.", None, "Dogs: 4 mg/kg PO.", None, "1/4 mg/kg"),
    "decimal comma": ("Dogs: 0,5 mg/kg PO.", None, "Dogs: 5 mg/kg PO.", None, "0,5 mg/kg"),
    "tablets": (
        "Dogs: 4 tablets PO.\nCats: 1 tablet PO.",
        None,
        "Cats: 4 tablets PO.",
        None,
        "Cats: 1 tablet",
    ),
    "spot-on": ("Dogs: 45% spot-on. Cats: 0.05% spot-on.", None, "Cats: 45% spot-on.", None, "Cats: 0.05%"),
    "tablet strength": ("Dogs: one 25-mcg tablet PO.", None, "Dogs: one 25-mg tablet PO.", None, "25-mcg"),
    "species": (
        "Fictozolam is well tolerated in dogs but causes blindness in cats.",
        None,
        "Fictozolam is well tolerated in cats.",
        None,
        "causes blindness in cats",
    ),
    "two sentences": (
        "Fictozolam is safe in dogs. Placebrine is safe in cats.",
        None,
        "Fictozolam is safe in cats.",
        None,
        "Placebrine is safe in cats",
    ),
    "drug": (
        "Dogs: premedicate with placebrine, then give fictozolam 50 mg/kg IV.",
        None,
        "Dogs: placebrine 50 mg/kg IV.",
        None,
        "then give fictozolam 50 mg/kg",
    ),
    "drug heading": (
        "Fictozolam\nDogs: 1 mg/kg PO.\nPlacebrine\nDogs: 50 mg/kg PO.",
        "Dogs: 50 mg/kg PO",
        "Fictozolam for dogs: 50 mg/kg PO.",
        F,
        "Placebrine Dogs: 50 mg/kg",
    ),
    "contra-indicated": (
        "Fictozolam is contra-indicated in cats.",
        None,
        "Fictozolam is indicated in cats.",
        None,
        "contra-indicated in cats",
    ),
    "withhold": (
        "Withhold fictozolam in cats with renal disease.",
        None,
        "Give fictozolam in cats with renal disease.",
        None,
        "Withhold fictozolam",
    ),
    "quote cut short": (
        "It is a myth that fictozolam is safe in cats.",
        "fictozolam is safe in cats",
        "Fictozolam is safe in cats.",
        None,
        "It is a myth",
    ),
    "line wrap": (
        "Fictozolam should not be given\nto cats with renal disease.",
        "to cats with renal disease.",
        "Fictozolam can be given to cats with renal disease.",
        F,
        "should not be given to cats",
    ),
    "heading on its own line": (
        "Contraindications and warnings\nCats with renal disease.",
        "Cats with renal disease",
        "Fictozolam for cats with renal disease.",
        F,
        "Contraindications and warnings Cats",
    ),
    "heading two sentences back": (
        "Contraindications and warnings:\nDogs with heart disease. Cats with renal disease.",
        "Cats with renal disease",
        "Fictozolam for cats with renal disease.",
        F,
        "Contraindications and warnings",
    ),
    "do not use in, as a list": (
        "Do not use in:\n- dogs with heart disease\n- cats with renal disease",
        "cats with renal disease",
        "Fictozolam for cats with renal disease.",
        F,
        "Do not use in: - dogs with heart disease - cats with renal disease",
    ),
    "wrong sentence matched": (
        "Do not give fictozolam to cats. Give fictozolam to dogs with food each morning.",
        None,
        "Give fictozolam to cats with food each morning.",
        None,
        "Do not give fictozolam to cats",
    ),
    "loading dose": (
        "Dogs: 20 mg/kg PO loading dose, then 5 mg/kg PO q24h.",
        None,
        "Dogs: 20 mg/kg PO q24h.",
        None,
        "loading dose, then 5 mg/kg",
    ),
    "weight band": (
        "Dogs 2-5 kg: 10 mg PO. Dogs 20-40 kg: 100 mg PO.",
        None,
        "Dogs 2-5 kg: 100 mg PO.",
        None,
        "Dogs 20-40 kg: 100 mg",
    ),
    "maximum": ("Dogs: max. 20 mg/kg PO.", "20 mg/kg PO", "Dogs: 20 mg/kg PO.", None, "max. 20 mg/kg"),
    "vitamin": ("Give vitamin K to dogs.", None, "Give vitamin D to dogs.", None, "vitamin K"),
    "unit in words": (
        "Dogs: 50 milligrams/kg PO. Cats: 5 milligrams/kg PO.",
        None,
        "Cats: 50 milligrams/kg PO.",
        None,
        "Cats: 5 milligrams/kg",
    ),
}


# The wrong claims the verifier lets through, so the book's words are what protects the vet. The others are
# refused outright. Pinned, so that a change in either direction is seen.
SHOWN = {
    "contra-indicated",
    "drug heading",
    "heading on its own line",
    "line wrap",
    "species",
    "two sentences",
    "vitamin",
    "withhold",
    "wrong sentence matched",
}


def animal(said: str) -> str:
    return "cat" if "cat" in said.lower() else "dog"


@pytest.mark.parametrize("name", sorted(WRONG))
def test_a_wrong_claim_is_never_shown(name: str) -> None:
    text, quote, said, section, must_show = WRONG[name]
    response, _ = ask(text, (quote or text, said), section=section, species=animal(said))
    assert (response.kind == "answer") == (name in SHOWN)
    if response.kind == "answer":  # the whole passage is shown, so the book's own correction is there too
        assert must_show in response.answer
        assert response.citations[0].quote == " ".join(text.split())


@pytest.mark.parametrize("name", sorted(WRONG))
def test_a_writer_cannot_show_a_wrong_claim_either(name: str) -> None:
    text, quote, said, section, must_show = WRONG[name]

    def writer(request: QueryRequest, claims: Sequence[Claim]) -> str:
        return f"{said} [1]"

    response, _ = ask(text, (quote or text, said), section=section, species=animal(said), writer=writer)
    if response.kind == "answer":
        assert must_show in response.answer
        assert f"{said} [1]" not in response.answer.splitlines()


def test_a_dose_for_another_species_than_the_one_asked_about_is_not_shown() -> None:
    claim = ("Dogs: 50 mg/kg PO", "Dogs: 50 mg/kg PO.")
    assert ask("Dogs: 50 mg/kg PO.", claim, section=F, species="dog")[0].kind == "answer"
    assert ask("Dogs: 50 mg/kg PO.", claim, section=F, species="cat")[0].kind == "no_evidence"


def test_the_same_passage_is_shown_once() -> None:
    text = "Fictozolam is given to dogs at 2 mg/kg PO every 12 hours. Fictozolam should not be used in cats."
    response, _ = ask(
        text,
        (text[:56], text[:56] + "."),
        (text[58:-1], "Do not use fictozolam in cats."),
        section=F,
        writer=lambda *_: "Dogs: fictozolam 2 mg/kg PO [1].",
    )
    assert response.answer.count("2 mg/kg") == 1 and "should not be used in cats" in response.answer
    assert len(response.citations) == 1


def test_citation_details_of_another_source_give_no_answer() -> None:
    text = "Fictozolam is sedative in dogs."
    wrong = Citation(
        source_id="another-book",
        title="Wrong book",
        pdf_page_start=1,
        pdf_page_end=1,
        quote="placeholder",
        licence=LicenceStatus.CLEARED,
    )
    draft = Draft(
        [Claim(claim_id="c", text=text, quote=text, source_ids=["syn"])],
        [Passage(source_id="syn", text=text)],
        {"syn": wrong},
    )
    request = QueryRequest(question="Is fictozolam sedative?")
    response = answer_query(request, MemoryAuditSink(BUNDLE), draft_source=lambda _: draft)
    assert response.kind == "blocked"


def test_what_was_withheld_is_audited_without_book_text() -> None:
    text = "Fictozolam is sedative in dogs [2]."
    _, sink = ask(text, (text[:30], text[:30] + "."))
    [record] = [r for r in sink.all_records() if r.stage == "output_recheck"]
    assert record.content()["payload"]["withheld"] == [{"claim_id": "c0", "reason": "uncited"}]
    assert "sedative" not in record.body
