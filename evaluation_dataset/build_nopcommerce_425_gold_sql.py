"""Build the all-425 author-led gold SQL reference artifact.

This generator never calls AEGIS's compiler.  It converts the committed target
intents into reference SQL via gold_sql_nopcommerce.py, which is maintained
separately from the AEGIS compiler.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from gold_sql_nopcommerce import render

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evaluation_dataset" / "nopcommerce_500_natural_questions.json"
OUT = ROOT / "evaluation_dataset" / "nopcommerce_425_gold_sql_references.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    questions = [item for item in dataset["questions"] if item["expected_outcome"] == "answer"]
    references = []
    for item in questions:
        reference = render(item["intent"])
        references.append({
            "id": item["id"],
            "prompt": item["prompt"],
            "capability": item["capability"],
            "target_intent": item["intent"],
            "business_interpretation": _interpret(item["intent"]),
            "oracle_family": reference["family"],
            "gold_sql": reference["sql"],
            "params": reference["params"],
        })
    payload = {
        "title": "nopCommerce 425 Supported Prompt Gold SQL References",
        "method": "author_led_compiler_independent_static_reference_sql",
        "scope": "Reference SQL for all questions marked answerable in the fixed 500-question corpus. It is for SQL semantic-alignment review, not result-set verification or external validation.",
        "dataset_sha256": sha256(DATASET),
        "supported_total": len(references),
        "references": references,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(references)} references)")


def _interpret(intent: dict) -> str:
    metric = intent.get("metric_term") or "record listing"
    dimension = intent.get("dimension_term")
    period = intent.get("time_term")
    text = metric.replace("_", " ")
    if dimension:
        text += " by " + dimension.replace("_", " ")
    if period:
        text += " for " + period
    if intent.get("filters"):
        text += " with the requested predicate"
    if intent.get("limit"):
        text += f", top {intent['limit']}"
    return text + "."


if __name__ == "__main__":
    main()
