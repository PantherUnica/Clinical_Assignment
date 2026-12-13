"""Kaggle's free GPU, driven from the laptop (P3-D2): private datasets in, private notebooks run, output back.

Kaggle's token is read from `.env` (KAGGLE_USERNAME, and KAGGLE_API_TOKEN or the older KAGGLE_KEY) and passed
to the kaggle tool only. It is never printed. Nothing is ever made public.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from vetai.config import STAGE_DIR, env_file_path, local_root

WORK = local_root() / "kaggle"
KAGGLE = Path(sys.executable).parent / "kaggle.exe"
TEMPLATE = STAGE_DIR / "training" / "kaggle" / "answer.py"


def _from_env_file() -> dict[str, str]:
    """Only the Kaggle lines of `.env`; nothing else in it is read into this process."""
    found = {}
    files = [f for f in (STAGE_DIR.parent / ".env", env_file_path()) if f.exists()]  # the latter wins
    for line in (line for f in files for line in f.read_text(encoding="utf-8").splitlines()):
        name, _, value = line.removeprefix("export ").partition("=")
        if name.strip() in ("KAGGLE_USERNAME", "KAGGLE_API_TOKEN", "KAGGLE_KEY"):
            found[name.strip()] = value.strip().strip('"')
    return found


def kaggle(*args: str, capture: bool = False) -> str:
    found = _from_env_file()
    if "KAGGLE_API_TOKEN" not in found and "KAGGLE_KEY" not in found:
        raise RuntimeError("KAGGLE_API_TOKEN is not in .env (KG-1)")
    done = subprocess.run(  # noqa: S603  the kaggle tool itself, with our own arguments
        [str(KAGGLE), *args], env={**os.environ, **found}, check=True, capture_output=capture, text=True
    )
    return done.stdout or ""


def user() -> str:
    if name := _from_env_file().get("KAGGLE_USERNAME"):
        return name
    raise RuntimeError("KAGGLE_USERNAME is not in .env (KG-1)")


def slug(model: str) -> str:
    return "vetai-" + re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def put_dataset(name: str, prompts: list[str], message: str) -> None:
    """The prompts as a private dataset: created the first time, a new version after."""
    folder = WORK / name
    folder.mkdir(parents=True, exist_ok=True)
    exists = (folder / "prompts.jsonl").exists()
    (folder / "prompts.jsonl").write_text("\n".join(prompts) + "\n", encoding="utf-8")
    meta = {"title": name, "id": f"{user()}/{name}", "licenses": [{"name": "other"}]}
    (folder / "dataset-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    if exists:
        kaggle("datasets", "version", "-p", str(folder), "-m", message, "-q", capture=True)
    else:  # private unless --public, which is never passed
        kaggle("datasets", "create", "-p", str(folder), "-q", capture=True)


def push(model: str, dataset: str, kernel: str) -> None:
    """A private GPU notebook that answers every prompt in the dataset with the model."""
    folder = WORK / kernel
    folder.mkdir(parents=True, exist_ok=True)
    code = TEMPLATE.read_text(encoding="utf-8")
    (folder / "answer.py").write_text(
        code.replace("__MODEL__", model).replace("__DATASET__", dataset), encoding="utf-8"
    )
    meta = {
        "id": f"{user()}/{kernel}",
        "title": kernel,
        "code_file": "answer.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,  # to fetch the model from its maker's page
        "dataset_sources": [f"{user()}/{dataset}"],
    }
    (folder / "kernel-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    kaggle("kernels", "push", "-p", str(folder), "--accelerator", "NvidiaTeslaT4", capture=True)


def status(kernel: str) -> str:
    """RUNNING, QUEUED, COMPLETE, ERROR or CANCEL..., as Kaggle reports it."""
    out = kaggle("kernels", "status", f"{user()}/{kernel}", capture=True)
    return out.strip().split()[-1].strip('"').rsplit(".", 1)[-1] if out.strip() else "UNKNOWN"


def dataset_ready(name: str) -> bool:
    return kaggle("datasets", "status", f"{user()}/{name}", capture=True).strip() == "ready"


def output(kernel: str) -> Path:
    folder = WORK / kernel / "output"
    folder.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", f"{user()}/{kernel}", "-p", str(folder), "-o", capture=True)
    return folder


def wait(check: Callable[[], bool], seconds: float, every: float = 20.0) -> None:
    """Calls check() until it is true; a timeout after `seconds`."""
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() > end:
            raise TimeoutError("Kaggle did not finish in time")
        time.sleep(every)
