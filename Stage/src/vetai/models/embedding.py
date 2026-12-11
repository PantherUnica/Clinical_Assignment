"""The search model: turns text into vectors, on this machine, with no network (P2-T03, ADR-008).

BAAI/bge-base-en-v1.5, MIT licence, pinned by revision and by the fingerprint of its file. It finds
passages; it writes nothing.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
import onnxruntime  # type: ignore[import-untyped, unused-ignore]
from tokenizers import Tokenizer

from vetai.config import local_root

Vectors = npt.NDArray[np.float32]

NAME = "BAAI/bge-base-en-v1.5"
REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
VERSION = f"{NAME}@{REVISION[:12]}"
DIMENSIONS = 768
FILES = {  # name in the model's repository: SHA-256
    "onnx/model.onnx": "9bc579acdba21c253c62a9bf866891355a63ffa3442b52c8a37d75b2ccb91848",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
}
_QUESTION = "Represent this sentence for searching relevant passages: "  # the model was trained with this
_LONGEST, _OVERLAP = 512, 64  # tokens: the model reads no more at once


class ModelFileError(RuntimeError):
    """A model file is missing, or is not the one that was pinned."""


def model_dir() -> Path:
    return local_root() / "models" / f"bge-base-en-v1.5-{REVISION[:12]}"


def check_files(folder: Path) -> None:
    for name, sha256 in FILES.items():
        path = folder / name
        if not path.exists():
            raise ModelFileError(f"{path} is missing. Run: python scripts/get_model.py")
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != sha256:
                raise ModelFileError(f"{path} is not the pinned file")


@dataclass(frozen=True)
class Encoded:
    """A text cut into parts the model can read at once."""

    parts: tuple[tuple[int, ...], ...]


class Embedder:
    def __init__(self, folder: Path | None = None) -> None:
        folder = folder or model_dir()
        check_files(folder)
        onnxruntime.disable_telemetry_events()
        self._session = onnxruntime.InferenceSession(
            str(folder / "onnx/model.onnx"), providers=["CPUExecutionProvider"]
        )
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.no_padding()
        self._tokenizer.enable_truncation(_LONGEST, stride=_OVERLAP)

    def encode(self, text: str) -> Encoded:
        first = self._tokenizer.encode(text)
        return Encoded(tuple(tuple(e.ids) for e in (first, *first.overflowing)))

    def question(self, text: str) -> Vectors:
        vector: Vectors = self.run([self.encode(_QUESTION + text).parts[0]])[0]
        return vector

    def run(self, parts: list[tuple[int, ...]]) -> Vectors:
        """One vector of length 1 for each part."""
        longest = max(len(p) for p in parts)
        ids = np.zeros((len(parts), longest), dtype=np.int64)
        mask = np.zeros_like(ids)
        for n, part in enumerate(parts):
            ids[n, : len(part)], mask[n, : len(part)] = part, 1
        wanted = {i.name for i in self._session.get_inputs()}
        feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        out = self._session.run(None, {k: v for k, v in feed.items() if k in wanted})[0]
        first = out[:, 0].astype(np.float32)  # the model puts the text's meaning in its first token
        vectors: Vectors = first / np.linalg.norm(first, axis=1, keepdims=True)
        return vectors


def literal(vector: Vectors) -> str:
    """The vector as Postgres reads it."""
    return "[" + ",".join(f"{x:.7g}" for x in vector.tolist()) + "]"
