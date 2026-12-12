"""Runs on a Kaggle GPU notebook, never on the laptop (P3-D2): one model answers every prompt.

scripts/kaggle_run.py fills in MODEL and DATASET, pushes this file, and fetches what it writes. The replies
are not trusted here: the laptop reads and verifies them.
"""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

MODEL = "__MODEL__"  # a Hugging Face model id, from the maker's own page
DATASET = "__DATASET__"

try:
    socket.getaddrinfo("huggingface.co", 443)
except OSError:
    sys.exit(
        "NO INTERNET in this notebook: verify the Kaggle account's phone number (Settings), then push again"
    )
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers", "accelerate"], check=True)

import torch  # noqa: E402  installed above
import transformers  # noqa: E402
from huggingface_hub import model_info  # noqa: E402

info = model_info(MODEL)
tokenizer = transformers.AutoTokenizer.from_pretrained(MODEL, revision=info.sha)
load = {"revision": info.sha, "dtype": torch.float16, "device_map": "auto"}  # T4s have no bf16
try:
    model = transformers.AutoModelForCausalLM.from_pretrained(MODEL, **load)
except Exception:  # noqa: BLE001  models that also read images load through another class
    model = transformers.AutoModelForImageTextToText.from_pretrained(MODEL, **load)
model.eval()

out = Path("/kaggle/working")
found = sorted(Path("/kaggle/input").rglob("prompts.jsonl"))  # where Kaggle mounts it has changed before
assert len(found) == 1 and DATASET in str(found[0]), f"expected one prompts.jsonl from {DATASET}: {found}"
prompts = found[0].read_text(encoding="utf-8").splitlines()
with (out / "answers.jsonl").open("w", encoding="utf-8") as f:
    for line in prompts:
        row = json.loads(line)
        ids = tokenizer.apply_chat_template(
            row["messages"],
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
            enable_thinking=False,
        )["input_ids"].to(model.device)
        started = time.perf_counter()
        with torch.no_grad():
            new = model.generate(ids, max_new_tokens=1024, do_sample=False)[0][ids.shape[1] :]
        raw = tokenizer.decode(new, skip_special_tokens=True)
        f.write(json.dumps({"id": row["id"], "raw": raw, "seconds": time.perf_counter() - started}) + "\n")
        f.flush()

meta = {
    "model": MODEL,
    "revision": info.sha,
    "transformers": transformers.__version__,
    "gpu": torch.cuda.get_device_name(0),
    "prompts": len(prompts),
}
(out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
