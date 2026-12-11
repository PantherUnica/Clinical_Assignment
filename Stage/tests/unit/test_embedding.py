"""The search model (P2-T03.2). These tests need the model file: python scripts/get_model.py."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from vetai.models.embedding import DIMENSIONS, FILES, Embedder, ModelFileError, check_files, model_dir


@pytest.fixture(scope="module")
def embedder() -> Embedder:
    if not model_dir().exists():
        pytest.skip("the search model is not downloaded")
    return Embedder()


def test_the_same_text_gives_the_same_vector(embedder: Embedder) -> None:
    question = "How is kidney disease in a cat treated?"
    first = embedder.question(question)
    assert first.shape == (DIMENSIONS,) and abs(float(np.linalg.norm(first)) - 1) < 1e-5
    assert (first == embedder.question(question)).all()


def test_a_related_sentence_is_closer_and_padding_does_not_matter(embedder: Embedder) -> None:
    question = embedder.question("How is kidney disease in a cat treated?")
    near = embedder.encode("Chronic renal failure in felines is managed with diet.").parts[0]
    far = embedder.encode("Radiographs need a grid.").parts[0]
    together = embedder.run([near, far])
    assert float(question @ together[0]) > float(question @ together[1]) + 0.2
    assert np.allclose(together[1], embedder.run([far])[0], atol=1e-4)


def test_a_long_text_is_read_to_its_end(embedder: Embedder) -> None:
    parts = embedder.encode("The dog was given fluids. " * 300).parts
    assert len(parts) > 2 and max(len(p) for p in parts) <= 512


def test_a_wrong_model_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ModelFileError, match="missing"):
        check_files(tmp_path)
    for name in FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"something else")
    with pytest.raises(ModelFileError, match="not the pinned file"):
        check_files(tmp_path)
