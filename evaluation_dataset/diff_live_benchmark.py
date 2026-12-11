"""
Diff two live-benchmark runs to show which questions flipped resolution outcome.

Use after a code change to the resolver or mapper: re-run the live benchmark
into a new results file, then compare it with the previous one. Each question
whose ``resolution_outcome`` differs between the two runs is printed, followed
by a summary of the transitions. Stdlib only; always exits 0.

Example:
    python3 evaluation_dataset/diff_live_benchmark.py --new path/to/new_results.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OLD = ROOT / "evaluation_dataset" / "nopcommerce_500_live_benchmark_results.json"
ABSENT = "<absent>"


def load_rows(path: str) -> dict[str, dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return {row["id"]: row for row in payload.get("results", [])}


def main() -> int:
    parser = argparse.ArgumentParser(description="Diff resolution outcomes between two live-benchmark runs.")
    parser.add_argument("--old", default=str(DEFAULT_OLD))
    parser.add_argument("--new", required=True)
    args = parser.parse_args()

    old_rows = load_rows(args.old)
    new_rows = load_rows(args.new)
    ids = sorted(set(old_rows) | set(new_rows))

    changed = 0
    transitions = {"answer->reject": 0, "answer->clarify": 0, "other": 0}
    for qid in ids:
        old = old_rows.get(qid, {})
        new = new_rows.get(qid, {})
        old_outcome = old.get("resolution_outcome", ABSENT)
        new_outcome = new.get("resolution_outcome", ABSENT)
        if old_outcome == new_outcome:
            continue
        changed += 1
        expected = new.get("expected_outcome", old.get("expected_outcome", ""))
        prompt = new.get("prompt", old.get("prompt", ""))[:70]
        print(f"{qid}  {expected}  {old_outcome} -> {new_outcome}   {prompt}")
        if old_outcome == "answer" and new_outcome == "reject":
            transitions["answer->reject"] += 1
        elif old_outcome == "answer" and new_outcome == "clarify":
            transitions["answer->clarify"] += 1
        else:
            transitions["other"] += 1

    print()
    print(f"Questions compared: {len(ids)}")
    print(f"Changed outcome:    {changed}")
    print(f"  answer -> reject:  {transitions['answer->reject']}")
    print(f"  answer -> clarify: {transitions['answer->clarify']}")
    print(f"  other:             {transitions['other']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
