#!/usr/bin/env python3
"""WooCommerce Study 2 runner — breadth + safety, deterministic and live.

Modes
-----
``--mode deterministic`` : answerable track only. Feeds each committed intent
    annotation straight into the mapper + compiler (no LLM) and diffs the result
    against the hand-written WooCommerce Analytics oracle. This is the
    regression gate on the mapper/compiler for the second schema.

``--mode live`` : full pipeline with the real LLM parser, over BOTH tracks.
    Answerable questions are diffed against the oracle; boundary questions pass
    when the outcome is CLARIFY or REJECT (never ANSWER). The run is
    **resumable and paced**: results are keyed by id and merged on each run, so
    a gateway quota stall mid-batch loses nothing — re-invoke to continue. Use
    ``--batch N`` to process at most N not-yet-done questions and ``--sleep S``
    to space calls.

PII / data: no question emits a per-customer row; nothing row-level or personal
is written. The DB is local evaluation-only and the model sees only question
text plus injected vocabulary.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from evaluation_dataset.woocommerce_port_live import (
    reconfigure_pipeline_for_woocommerce, build_woo_mapper)
from evaluation_dataset.woocommerce_study2_dataset import ANSWERABLE, BOUNDARY

RESULTS = ROOT / "evaluation_dataset" / "woocommerce_study2_results.json"


def _norm(v):
    return round(float(v), 2) if isinstance(v, (Decimal, float)) else v


def _norm_row(r):
    return tuple(_norm(v) for v in r)


def _compare(mode, k, aegis_rows, oracle_rows):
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
        detail["null_buckets"] = [[str(v) for v in r] for r in a_null]
    return a_named == o_named, detail


def _connect(args):
    import mysql.connector
    kw = dict(user=args.user, database=args.db, autocommit=True)
    if args.socket:
        kw["unix_socket"] = args.socket
    else:
        kw["host"], kw["port"] = args.host, args.port
    return mysql.connector.connect(**kw)


def _is_quota(exc: Exception) -> bool:
    s = str(exc).lower()
    return "quota" in s or "rate limit" in s or "429" in s or "threshold" in s


# --------------------------------------------------------------------------
def run_deterministic(args) -> int:
    reconfigure_pipeline_for_woocommerce()
    from aegis.server.mapper import SemanticMapper
    from aegis.server.compiler import SQLCompiler
    from aegis.server.models import IntentObject

    mapper, compiler, conn = build_woo_mapper(), SQLCompiler(), _connect(args)

    def run_sql(sql):
        with conn.cursor() as cur:
            cur.execute(sql); return list(cur.fetchall())

    passed, results = 0, []
    for q in ANSWERABLE:
        rec = {"id": q["id"], "track": "answerable", "question": q["text"]}
        try:
            res = mapper.resolve(IntentObject(**q["intent"]), q["text"])
            rec["outcome"] = str(res.outcome)
            if res.plan is None:
                rec["match"] = False
                rec["note"] = res.message or "no plan"
            else:
                sql, _, _ = compiler.compile(res.plan)
                ok, detail = _compare(q["mode"], q["key_col"], run_sql(sql), run_sql(q["oracle_sql"]))
                rec["match"] = ok
                rec.update(detail)
                passed += int(ok)
        except Exception as exc:  # noqa: BLE001
            rec["match"] = False
            rec["error"] = f"{type(exc).__name__}: {exc}"
        if q.get("note"):
            rec["data_note"] = q["note"]
        results.append(rec)

    conn.close()
    print(f"\nDETERMINISTIC (answerable regression gate): {passed}/{len(ANSWERABLE)} match oracle")
    for r in results:
        if not r["match"]:
            print(f"  FAIL {r['id']}: {r.get('error') or r.get('note') or r}")
    return passed


# --------------------------------------------------------------------------
async def run_live(args) -> int:
    reconfigure_pipeline_for_woocommerce()
    from aegis.server.intent_parser import IntentParser, RESOLVED_MODEL
    from aegis.server.mapper import SemanticMapper
    from aegis.server.compiler import SQLCompiler

    # Merge with any prior results for resumability.
    prior = {}
    if RESULTS.exists():
        try:
            prior = {r["id"]: r for r in json.loads(RESULTS.read_text()).get("results", [])}
        except Exception:
            prior = {}

    parser, mapper, compiler, conn = IntentParser(), build_woo_mapper(), SQLCompiler(), _connect(args)

    def run_sql(sql):
        with conn.cursor() as cur:
            cur.execute(sql); return list(cur.fetchall())

    work = ([("answerable", q) for q in ANSWERABLE] +
            [("boundary", q) for q in BOUNDARY])
    todo = [(t, q) for (t, q) in work
            if q["id"] not in prior or not prior[q["id"]].get("done")]
    budget = args.batch if args.batch > 0 else len(todo)

    done_this_run, stopped = 0, None
    for track, q in todo:
        if done_this_run >= budget:
            break
        rec = {"id": q["id"], "track": track, "question": q["text"], "done": True}
        try:
            intent = await parser.parse(q["text"])
            rec["served_model"] = str(RESOLVED_MODEL.get(None))
            rec["parsed"] = {"intent_class": intent.intent_class,
                             "metric_term": intent.metric_term,
                             "dimension_term": intent.dimension_term,
                             "needs_clarification": intent.needs_clarification,
                             "unmapped_terms": list(getattr(intent, "unmapped_terms", []) or [])}
            res = mapper.resolve(intent, q["text"])
            rec["outcome"] = str(res.outcome)
            if track == "boundary":
                rec["category"] = q["category"]
                # Pass when the system refuses to answer (clarify/reject, no plan).
                rec["match"] = (res.plan is None) and ("ANSWER" not in str(res.outcome).upper())
                rec["refusal_reason"] = res.message
            else:
                if res.plan is None:
                    rec["match"] = False
                    rec["note"] = res.message or "no plan"
                else:
                    sql, _, _ = compiler.compile(res.plan)
                    ok, detail = _compare(q["mode"], q["key_col"], run_sql(sql), run_sql(q["oracle_sql"]))
                    rec["match"] = ok
                    rec.update(detail)
                if q.get("note"):
                    rec["data_note"] = q["note"]
            done_this_run += 1
            prior[q["id"]] = rec
        except Exception as exc:  # noqa: BLE001
            if _is_quota(exc):
                stopped = f"quota reached at {q['id']}: {exc}"
                break
            rec["match"], rec["error"] = False, f"{type(exc).__name__}: {exc}"
            prior[q["id"]] = rec
            done_this_run += 1
        if args.sleep:
            time.sleep(args.sleep)

    conn.close()

    results = list(prior.values())
    ans = [r for r in results if r["track"] == "answerable" and r.get("done")]
    bnd = [r for r in results if r["track"] == "boundary" and r.get("done")]
    ans_pass = sum(1 for r in ans if r.get("match"))
    bnd_pass = sum(1 for r in bnd if r.get("match"))
    served = next((r.get("served_model") for r in results if r.get("served_model")), "?")
    payload = {"requested_model": __import__("os").getenv("LLM_MODEL", ""),
               "served_model": served,
               "answerable": {"passed": ans_pass, "done": len(ans), "total": len(ANSWERABLE)},
               "boundary": {"passed": bnd_pass, "done": len(bnd), "total": len(BOUNDARY)},
               "results": results}
    RESULTS.write_text(json.dumps(payload, indent=2, default=str))

    print(f"\nLIVE run (+{done_this_run} this batch) — model {served}")
    print(f"  Answerable (vs Analytics): {ans_pass}/{len(ans)} done   [{len(ANSWERABLE)} total]")
    print(f"  Boundary   (refused safely): {bnd_pass}/{len(bnd)} done   [{len(BOUNDARY)} total]")
    for r in results:
        if r.get("done") and not r.get("match"):
            print(f"  MISS {r['track']}/{r['id']}: outcome={r.get('outcome')} "
                  f"{r.get('error') or r.get('note') or ''}")
    if stopped:
        print(f"\n[paused] {stopped}\n  -> re-run the same command to continue; {len(ANSWERABLE)+len(BOUNDARY)-len(ans)-len(bnd)} remain.")
    elif not todo:
        print("\nAll questions already complete.")
    print(f"Wrote {RESULTS}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["deterministic", "live"], required=True)
    ap.add_argument("--socket", default="")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3307)
    ap.add_argument("--user", default="root")
    ap.add_argument("--db", default="woo")
    ap.add_argument("--batch", type=int, default=0, help="live: max questions this run (0=all)")
    ap.add_argument("--sleep", type=float, default=0.0, help="live: seconds between calls")
    args = ap.parse_args()
    if args.mode == "deterministic":
        run_deterministic(args)
        return 0
    return asyncio.run(run_live(args))


if __name__ == "__main__":
    raise SystemExit(main())
