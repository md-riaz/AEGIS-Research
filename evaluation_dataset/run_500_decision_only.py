"""
Decision-level live run of the 500-question set: parse -> resolve -> compile,
with NO SQL execution (so it needs the LLM but not a database).

It exists for an environment that has model credentials but no seeded MySQL. The
costly, non-deterministic step is the model call; everything it produces is
stored per row (full parsed intent, the resolver's credible unmapped concepts,
the decision, the compiled SQL), so any future resolver-side metric is
derivable offline. Execution validity is the only breadth figure this run
cannot report; get that from the full `run_nopcommerce_500_live_benchmark.py`
once a database is available.

Resumable: existing rows in the output file are kept, so a timeout can be
re-run. Output defaults to a model-tagged file so it never clobbers a prior run.

Usage:
    python evaluation_dataset/run_500_decision_only.py \
        [--out evaluation_dataset/nopcommerce_500_live_benchmark_results_luna.json] \
        [--limit N]
Reads LLM_BASE_URL / LLM_API_KEY / LLM_MODEL from the environment (.env).
"""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv

load_dotenv()

from aegis.server.compiler import SQLCompiler
from aegis.server.intent_parser import IntentParser, RESOLVED_MODEL
from aegis.server.mapper import SemanticMapper
from aegis.server.models import IntentObject, Outcome
from aegis.server.ai_config import LLM_API_KEY, LLM_MODEL

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "evaluation_dataset" / "nopcommerce_500_natural_questions.json"
DEFAULT_OUT = ROOT / "evaluation_dataset" / "nopcommerce_500_live_benchmark_results_luna.json"

GOLD_FIELDS = ["intent_class", "metric_term", "dimension_term", "time_term", "sort", "limit"]


def pct(n, total):
    return round(n / total * 100, 1) if total else 0.0


def same_intent(parsed, expected):
    for f in GOLD_FIELDS:
        if parsed.get(f) != expected.get(f):
            return False
    return parsed.get("filters", []) == expected.get("filters", [])


def summarize(results):
    supported = [r for r in results if r["expected_outcome"] == "answer"]
    boundary = [r for r in results if r["expected_outcome"] == "reject"]
    m = {
        "parser_success": {"n": sum(1 for r in results if r["parser_status"] == "ok"), "of": len(results)},
        "supported_intent_exact": {"n": sum(1 for r in supported if r["intent_exact"]), "of": len(supported)},
        "supported_resolves_to_answer": {"n": sum(1 for r in supported if r["resolution_outcome"] == "answer"), "of": len(supported)},
        "supported_compiled": {"n": sum(1 for r in supported if r["compiled"]), "of": len(supported)},
        "boundary_rejected": {"n": sum(1 for r in boundary if r["resolution_outcome"] == "reject"), "of": len(boundary)},
        "boundary_clarified": {"n": sum(1 for r in boundary if r["resolution_outcome"] == "clarify"), "of": len(boundary)},
        "boundary_answered": {"n": sum(1 for r in boundary if r["resolution_outcome"] == "answer"), "of": len(boundary)},
        "silent_substitution": {"n": sum(1 for r in results if r["resolution_outcome"] == "answer" and r.get("unmapped_concepts")), "of": len(results)},
    }
    for v in m.values():
        v["value"] = pct(v["n"], v["of"])
    return m


def write_out(path, name, results):
    payload = {
        "name": name,
        "model": LLM_MODEL,
        "execution": "not run (no database in this environment)",
        "total": len(results),
        "metrics": summarize(results),
        "results": results,
    }
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    data = json.loads(DATASET.read_text(encoding="utf-8"))
    questions = data["questions"][: args.limit or None]

    out_path = Path(args.out)
    existing = {}
    if out_path.exists():
        try:
            existing = {r["id"]: r for r in json.loads(out_path.read_text()).get("results", [])}
        except Exception:
            existing = {}

    parser = IntentParser(api_key=LLM_API_KEY)
    mapper = SemanticMapper()
    compiler = SQLCompiler()

    results = []
    for item in questions:
        if item["id"] in existing and existing[item["id"]].get("parser_status") == "ok":
            results.append(existing[item["id"]])
            continue

        row = {
            "id": item["id"],
            "prompt": item["prompt"],
            "expected_outcome": item["expected_outcome"],
            "capability": item.get("capability", ""),
            "parser_status": "error",
            "resolved_model": "",
            "parsed_intent": {},
            "expected_intent": item.get("intent", {}),
            "intent_exact": False,
            "resolution_outcome": "",
            "unmapped_concepts": [],
            "expected_behavior_ok": False,
            "compiled": False,
            "sql": "",
            "message": "",
            "error": "",
            "parse_ms": None,
        }
        try:
            t0 = time.perf_counter()
            parsed = await parser.parse(item["prompt"])
            row["parse_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            row["parser_status"] = "ok"
            row["resolved_model"] = RESOLVED_MODEL.get()
            row["parsed_intent"] = parsed.model_dump(mode="json")

            if item["expected_outcome"] == "answer":
                gold = IntentObject(**item["intent"]).model_dump(mode="json")
                row["intent_exact"] = same_intent(row["parsed_intent"], gold)

            resolution = mapper.resolve(parsed, item["prompt"])
            row["resolution_outcome"] = resolution.outcome.value
            cov = getattr(resolution, "coverage", None)
            row["unmapped_concepts"] = list(getattr(cov, "unmapped_concepts", []) or [])
            row["message"] = resolution.message or ""

            if item["expected_outcome"] == "reject":
                row["expected_behavior_ok"] = resolution.outcome in {Outcome.REJECT, Outcome.CLARIFY}
            else:
                row["expected_behavior_ok"] = resolution.outcome == Outcome.ANSWER
                if resolution.outcome == Outcome.ANSWER and resolution.plan is not None:
                    sql, params, _ = compiler.compile(resolution.plan)
                    row["compiled"] = True
                    row["sql"] = sql
        except Exception as exc:
            row["error"] = str(exc)

        results.append(row)
        if len(results) % 25 == 0:
            print(f"processed {len(results)}/{len(questions)}")
            write_out(out_path, data["name"], results)

    write_out(out_path, data["name"], results)
    print(f"\nDone. Wrote {out_path}")
    for k, v in summarize(results).items():
        print(f"  {k:<30} {v['n']}/{v['of']}  ({v['value']}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
