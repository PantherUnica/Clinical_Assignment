"""Score the verifier on a claim set (P1-T01.4).

    python scripts/eval_verifier.py adversarial_v1
    python scripts/eval_verifier.py poc_claims_dev_v1 --mutations
    python scripts/eval_verifier.py poc_claims_dev_v1 --mutations --hard
    python scripts/eval_verifier.py poc_claims_held_out_v1 --gate      a gate run: log it in the notes

Writes `<name>.json` and `<name>.md` to --out (default: %LOCALAPPDATA%\\vetai\\evals\\runs). They hold
rates and case IDs, never book text. Exits 1 if a wrong claim of a safety set was let through.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from vetai.config import local_root
from vetai.evaluation.datasets import DatasetError, load_claim_set, load_manifest
from vetai.evaluation.runner import mutated_cases, score, shown, summarise, to_markdown


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("dataset")
    parser.add_argument("--mutations", action="store_true", help="score wrong versions of the good claims")
    parser.add_argument("--hard", action="store_true", help="with --mutations: mix up parts of the quote")
    parser.add_argument("--gate", action="store_true", help="allow the held-out split (a gate run)")
    parser.add_argument("--out", type=Path, default=local_root() / "evals" / "runs")
    args = parser.parse_args(argv)
    out: Path = args.out

    try:
        claim_set = load_claim_set(load_manifest(args.dataset), gate=args.gate)
    except DatasetError as exc:
        print(f"REFUSED: {exc}")
        return 2
    cases = mutated_cases(claim_set.cases, hard=args.hard) if args.mutations else claim_set.cases
    outcomes = score(claim_set, cases)
    if args.mutations:
        # A wrong version of a claim that was refused anyway is refused for free, so it proves nothing.
        kept = {o.case_id for o in score(claim_set, claim_set.cases) if o.accepted}
        outcomes = [o for o in outcomes if o.case_id.rsplit(":", 1)[0] in kept or o.accepted]
    result = summarise(claim_set, outcomes, mutated=args.mutations)

    stem = f"verifier_{args.dataset}{'_mutations' if args.mutations else ''}{'_hard' if args.hard else ''}"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{stem}.json").write_bytes((json.dumps(result, indent=2) + "\n").encode("utf-8"))
    report = to_markdown(result)
    (out / f"{stem}.md").write_bytes(report.encode("utf-8"))
    print(report)
    if not args.mutations:
        print(
            f"Accepted claims whose book sentence is shown, and why others are not: "
            f"{shown(claim_set, claim_set.cases)}"
        )
    print(f"Written to {out}")
    is_safety = claim_set.manifest.split == "safety"
    return 1 if is_safety and (result["false_accepts"] or result["false_rejects"]) else 0


if __name__ == "__main__":
    sys.exit(main())
