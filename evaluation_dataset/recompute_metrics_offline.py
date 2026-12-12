"""
Recompute the resolver-side metrics of a live benchmark run offline, with no
LLM call.

The expensive part of a live run is the model call that turns each question into
a typed intent. That intent is stored verbatim in the results file
(``parsed_intent``), and everything after it -- resolution, the ANSWER / CLARIFY
/ REJECT decision, the coverage report -- is deterministic. So when a change
touches only the resolver or the semantic layer (not the intent parser or its
prompt), the new numbers can be derived by replaying ``mapper.resolve`` over the
already-captured intents. No model, no cost.

This is the right tool for supervisor item 9 (a resolver-only change): it shows
what the current code does on the exact model outputs the previous run already
paid for. It does NOT re-execute SQL (that needs the database but no LLM), so
execution-validity figures are left to the live run or a DB replay; every
decision-level metric is recomputed here.

What it prints:
  - the recomputed metrics (answer rate at the decision level, boundary
    reject/clarify split, silent-substitution count, out-of-scope answered);
  - every question whose outcome changed versus what the file recorded.

Usage:
    python evaluation_dataset/recompute_metrics_offline.py \
        [--in evaluation_dataset/nopcommerce_500_live_benchmark_results.json]
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from aegis.server.mapper import SemanticMapper
from aegis.server.models import IntentObject, Outcome

HERE = os.path.dirname(__file__)
DEFAULT_IN = os.path.join(HERE, "nopcommerce_500_live_benchmark_results.json")


def pct(n, total):
    return round(n / total * 100, 1) if total else 0.0


def replay(rows):
    """Return (recomputed rows, changes). Each recomputed row gets a new
    'outcome' and 'unmapped_concepts' from replaying the current resolver over
    the stored intent. Rows whose model call failed are passed through."""
    mapper = SemanticMapper()
    recomputed = []
    changes = []
    for r in rows:
        new = {
            "id": r["id"],
            "prompt": r.get("prompt", ""),
            "expected_outcome": r.get("expected_outcome", ""),
            "old_outcome": r.get("resolution_outcome", ""),
            "parser_status": r.get("parser_status", ""),
            "outcome": "",
            "unmapped_concepts": [],
        }
        intent = r.get("parsed_intent") or {}
        if r.get("parser_status") == "ok" and intent:
            try:
                obj = IntentObject(**intent)
                res = mapper.resolve(obj, r.get("prompt", ""))
                new["outcome"] = res.outcome.value
                cov = getattr(res, "coverage", None)
                new["unmapped_concepts"] = list(getattr(cov, "unmapped_concepts", []) or [])
            except Exception as exc:  # a malformed stored intent is a parser-side failure
                new["outcome"] = "error"
                new["error"] = str(exc)
        else:
            new["outcome"] = r.get("resolution_outcome", "") or "parser_error"
        if new["outcome"] != new["old_outcome"]:
            changes.append(new)
        recomputed.append(new)
    return recomputed, changes


def summarize(recomputed):
    supported = [r for r in recomputed if r["expected_outcome"] == "answer"]
    boundary = [r for r in recomputed if r["expected_outcome"] == "reject"]
    metrics = {
        "supported_resolves_to_answer": {
            "n": sum(1 for r in supported if r["outcome"] == "answer"), "of": len(supported)},
        "boundary_rejected": {
            "n": sum(1 for r in boundary if r["outcome"] == "reject"), "of": len(boundary)},
        "boundary_clarified": {
            "n": sum(1 for r in boundary if r["outcome"] == "clarify"), "of": len(boundary)},
        "boundary_answered": {
            "n": sum(1 for r in boundary if r["outcome"] == "answer"), "of": len(boundary)},
        "silent_substitution": {
            "n": sum(1 for r in recomputed if r["outcome"] == "answer" and r["unmapped_concepts"]),
            "of": len(recomputed)},
    }
    for m in metrics.values():
        m["pct"] = pct(m["n"], m["of"])
    return metrics


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="in_path", default=DEFAULT_IN,
                    help="a live benchmark results JSON to replay")
    args = ap.parse_args()

    with open(args.in_path, encoding="utf-8") as fh:
        rows = json.load(fh)["results"]

    recomputed, changes = replay(rows)
    metrics = summarize(recomputed)

    print(f"Replayed {len(rows)} questions offline (no LLM) from {os.path.basename(args.in_path)}\n")
    print("Recomputed decision-level metrics:")
    for key, m in metrics.items():
        print(f"  {key:<30} {m['n']}/{m['of']}  ({m['pct']}%)")

    print(f"\nOutcome changed vs the recorded run: {len(changes)}")
    for c in changes:
        um = (" unmapped=" + ",".join(c["unmapped_concepts"])) if c["unmapped_concepts"] else ""
        print(f"  {c['id']}  {c['expected_outcome']:<7} {c['old_outcome'] or '<none>'} -> {c['outcome']}{um}   {c['prompt'][:60]}")

    print("\nNote: execution validity (SQL -> rows) is not recomputed here; it needs "
          "the database (no LLM). Decision-level metrics above are exact.")


if __name__ == "__main__":
    main()
