"""Download the pinned search model, once. This is the only step that needs the internet.

python scripts/get_model.py
"""

from __future__ import annotations

import hashlib
import shutil
import urllib.request

from vetai.models.embedding import FILES, NAME, REVISION, check_files, model_dir


def main() -> int:
    folder = model_dir()
    for name in FILES:
        path = folder / name
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        url = f"https://huggingface.co/{NAME}/resolve/{REVISION}/{name}"
        print(f"downloading {name}", flush=True)
        with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out, 1 << 20)
        with part.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != FILES[name]:
                part.unlink()
                raise SystemExit(f"{name} is not the pinned file, so it was deleted")
        part.replace(path)
    check_files(folder)
    print(f"{NAME} is in {folder} and matches its pinned fingerprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
