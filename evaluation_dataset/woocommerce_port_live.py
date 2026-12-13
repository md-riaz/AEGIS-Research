#!/usr/bin/env python3
"""WooCommerce port — LIVE end-to-end run (Phase 4).

Unlike ``woocommerce_port_validation.py`` (which feeds hand-built intent straight
to the compiler), this runs the **full pipeline with the live LLM parser**:

    natural-language question
        -> IntentParser.parse            (LIVE model call; intent only)
        -> SemanticMapper.resolve        (validation + grounding -> AnalysisPlan,
                                          or CLARIFY / REJECT)
        -> SQLCompiler.compile           (deterministic SQL)
        -> execute on the WooCommerce DB
        -> diff result set against the WooCommerce Analytics oracle

Every pipeline stage is pointed at the WooCommerce semantic layer by rebinding
the vocabulary the stages imported from the nopCommerce layer. The LLM sees only
the question text plus the injected WooCommerce vocabulary (metric/dimension ids
and descriptions) — never a customer row. The database is local and
evaluation-only; no row-level data or PII leaves this process.

Run:
    python3 evaluation_dataset/woocommerce_port_live.py \
        --socket /path/to/mysqld.sock --db woo
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from aegis.server import semantic_layer_woocommerce as W  # noqa: E402

# Names the pipeline modules import from the nopCommerce semantic layer. We
# rebind each on every module that already holds it, so parser vocabulary,
# mapper grounding and compiler all see WooCommerce.
_BROADCAST = [
    "METRICS", "DIMENSIONS", "JOIN_GRAPH", "ALIAS_TO_TABLE", "APPROVED_PREDICATES",
    "MANDATORY_PREDICATES", "MATRIX_SUMMARIES", "PREDICATE_FIELD", "TABLE_DATE_FIELDS",
    "FAN_OUT_TABLES", "ORDER_GRAIN_TABLES", "LISTING_PATTERNS", "SYNONYMS",
    "BUSINESS_LOGIC_MAPPINGS", "ROOT_HUB_TABLE", "ROOT_PREFERENCE", "BRIDGE_SIDES",
    "HUB_RANKING_ORDER_BY",
]
_MODULES = [
    "aegis.server.compiler", "aegis.server.coverage", "aegis.server.explain",
    "aegis.server.grounding", "aegis.server.intent_parser", "aegis.server.mapper",
    "aegis.server.visualization",
]


def reconfigure_pipeline_for_woocommerce() -> List[str]:
    import importlib
    changed = []
    for mod_name in _MODULES:
        mod = importlib.import_module(mod_name)
        for name in _BROADCAST:
            if hasattr(mod, name) and hasattr(W, name):
                setattr(mod, name, getattr(W, name))
                changed.append(f"{mod_name.split('.')[-1]}.{name}")
    # Compiler-owned class dicts.
    from aegis.server.compiler import SQLCompiler
    for name in ["TABLE_ALIASES", "JOIN_ORDER", "JOIN_CLAUSES", "TABLE_DATE_FIELDS", "SMART_JOINS"]:
        setattr(SQLCompiler, name, getattr(W, name))
        changed.append(f"SQLCompiler.{name}")
    return changed


def build_woo_mapper():
    """Construct a SemanticMapper whose grounding engine uses the WooCommerce
    vocabulary. The engine captures its metric/dimension lists as *default
    arguments* at import time, so rebinding the module global is not enough —
    the engine must be constructed explicitly with the WooCommerce objects.
    """
    from aegis.server.grounding import GroundingEngine
    from aegis.server.coverage import CoverageAnalyser
    from aegis.server.mapper import SemanticMapper
    engine = GroundingEngine(metrics=W.METRICS, dimensions=W.DIMENSIONS,
                             synonyms=dict(getattr(W, "SYNONYMS", {}) or {}))
    return SemanticMapper(engine=engine, analyser=CoverageAnalyser(engine))


def _norm(v: Any) -> Any:
    return round(float(v), 2) if isinstance(v, (Decimal, float)) else v


def _norm_row(row: tuple) -> tuple:
    return tuple(_norm(v) for v in row)


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", default="")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--user", default="root")
    ap.add_argument("--db", default="woo")
    args = ap.parse_args()

    changed = reconfigure_pipeline_for_woocommerce()

    from aegis.server.intent_parser import IntentParser, RESOLVED_MODEL  # noqa: E402
    from aegis.server.mapper import SemanticMapper  # noqa: E402
    from aegis.server.compiler import SQLCompiler  # noqa: E402
    from aegis.server.models import Outcome  # noqa: E402
    import mysql.connector  # noqa: E402

    # Reuse the committed question set + oracle SQL (text + oracle only; the
    # pre-built plans are ignored — the live parser produces the intent).
    from evaluation_dataset.woocommerce_port_validation import build_questions
    questions = build_questions()

    parser = IntentParser()
    mapper = build_woo_mapper()
    compiler = SQLCompiler()

    conn_kwargs: dict = dict(user=args.user, database=args.db, autocommit=True)
    if args.socket:
        conn_kwargs["unix_socket"] = args.socket
    else:
        conn_kwargs["host"] = args.host
        conn_kwargs["port"] = args.port
    conn = mysql.connector.connect(**conn_kwargs)

    def run_sql(sql: str) -> List[tuple]:
        with conn.cursor() as cur:
            cur.execute(sql)
            return list(cur.fetchall())

    def compare(mode, k, aegis_rows, oracle_rows):
        if mode == "scalar":
            a = _norm(aegis_rows[0][0]) if aegis_rows else None
            o = _norm(oracle_rows[0][0]) if oracle_rows else None
            return a == o, {"aegis": a, "oracle": o}

        def split(rows):
            named, nulls = [], []
            for r in rows:
                (nulls if r[k] in (None, "") else named).append(_norm_row(r))
            return sorted(named, key=lambda t: (str(t[k]), str(t))), nulls
        a_named, a_null = split(aegis_rows)
        o_named, o_null = split(oracle_rows)
        detail = {"aegis_named": [str(r[k]) for r in a_named],
                  "oracle_named": [str(r[k]) for r in o_named]}
        if a_null or o_null:
            detail["null_buckets"] = {"aegis": [[str(v) for v in r] for r in a_null]}
        return a_named == o_named, detail

    results = []
    passed = 0
    for q in questions:
        rec: dict = {"id": q.id, "question": q.text}
        try:
            intent = await parser.parse(q.text)
            rec["model_served"] = str(RESOLVED_MODEL.get(None))
            rec["intent"] = {
                "intent_class": getattr(intent, "intent_class", None),
                "metric_term": getattr(intent, "metric_term", None),
                "dimension_term": getattr(intent, "dimension_term", None),
                "needs_clarification": getattr(intent, "needs_clarification", None),
            }
            resolution = mapper.resolve(intent, q.text)
            outcome = getattr(resolution, "outcome", None)
            rec["outcome"] = str(outcome)
            plan = getattr(resolution, "plan", None)
            if plan is None:
                rec["match"] = False
                rec["note"] = getattr(resolution, "message", "no plan (CLARIFY/REJECT)")
            else:
                compiled_sql, _p, _r = compiler.compile(plan)
                rec["compiled_sql"] = compiled_sql
                ok, detail = compare(q.mode, q.key_col, run_sql(compiled_sql), run_sql(q.oracle_sql))
                rec["match"] = ok
                rec.update(detail)
                if ok:
                    passed += 1
        except Exception as exc:  # noqa: BLE001
            rec["match"] = False
            rec["error"] = f"{type(exc).__name__}: {exc}"
        results.append(rec)

    conn.close()

    print("=" * 74)
    print("WooCommerce port — LIVE end-to-end run (real LLM parser in the loop)")
    model = next((r.get("model_served") for r in results if r.get("model_served")), "?")
    print(f"Parser model served by gateway: {model}")
    print("=" * 74)
    for r in results:
        status = "PASS" if r.get("match") else "FAIL"
        it = r.get("intent", {})
        print(f"[{status}] {r['id']:22s} {r['question']}")
        print(f"         parsed: class={it.get('intent_class')} metric={it.get('metric_term')} "
              f"dim={it.get('dimension_term')} outcome={r.get('outcome')}")
        if "error" in r:
            print(f"         error: {r['error']}")
        elif "note" in r:
            print(f"         note: {r['note']}")
        elif "aegis" in r:
            print(f"         aegis={r['aegis']}  oracle={r['oracle']}")
        elif "aegis_named" in r:
            same = r["aegis_named"] == r["oracle_named"]
            print(f"         named_match={same}"
                  + (f"  +null_bucket={r['null_buckets']['aegis']}" if "null_buckets" in r else ""))
    print("-" * 74)
    print(f"RESULT: {passed}/{len(results)} live answers match WooCommerce Analytics")

    out = ROOT / "evaluation_dataset" / "woocommerce_port_live_results.json"
    import os
    out.write_text(json.dumps(
        {"requested_model": os.getenv("LLM_MODEL", ""), "served_model": model,
         "passed": passed, "total": len(results),
         "rebound_names": changed, "results": results}, indent=2, default=str))
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
