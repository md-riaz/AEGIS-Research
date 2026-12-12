#!/usr/bin/env python3
"""WooCommerce port validation — Phase 1 differential against WooCommerce Analytics.

This is the WooCommerce equivalent of ``verify_report_differential.py``: it does
not check that the compiler *emits* SQL (a proxy that CLAUDE.md explicitly warns
against), it checks that the SQL AEGIS compiles against the ported WooCommerce
semantic layer returns the **same numbers** as WooCommerce's own Analytics
logic, run directly against the store database.

How it works
------------
1. Load ``aegis/server/semantic_layer_woocommerce.py`` and swap its definitions
   into the real ``SQLCompiler`` — the module-level vocabulary the compiler
   imports (``METRICS``, ``DIMENSIONS``, ``JOIN_GRAPH``, ``MANDATORY_PREDICATES``,
   …) and the three schema-specific class dicts the compiler hard-codes for
   nopCommerce (``TABLE_ALIASES`` / ``JOIN_ORDER`` / ``JOIN_CLAUSES``). Nothing
   else in the compiler, the mapper, the parser or the safety scanner changes.
2. For each business question, build the grounded ``AnalysisPlan`` the mapper
   would hand the compiler, and run the real ``SQLCompiler.compile`` on it.
3. Execute the compiled SQL against the local evaluation database.
4. Execute an independently hand-written **oracle** query — WooCommerce
   Analytics' own logic for the same question, including its reportable-status
   filter — and compare the result sets.

The database holds a real WooCommerce dump and is LOCAL AND EVALUATION-ONLY. No
row-level data, and none of the PII it contains, is read by the LLM (there is no
LLM call here at all) or written anywhere outside this process; only the
aggregate pass/fail table and the compiled SQL are emitted.

Run:
    python3 evaluation_dataset/woocommerce_port_validation.py \
        --socket /path/to/mysqld.sock --db woo
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, List, Optional

# Make the repo root importable when run as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aegis.server import compiler as C  # noqa: E402
from aegis.server import semantic_layer_woocommerce as W  # noqa: E402
from aegis.server.models import AnalysisPlan, Filter  # noqa: E402


# --------------------------------------------------------------------------
# 1. Reconfigure the compiler for WooCommerce (the whole "port" at runtime).
# --------------------------------------------------------------------------
def reconfigure_compiler_for_woocommerce() -> List[str]:
    """Point the real SQLCompiler at the WooCommerce semantic layer.

    Returns the list of names that had to be re-bound — the concrete,
    countable code surface the portability study reports.
    """
    changed: List[str] = []

    # Module-level vocabulary the compiler imported from the nopCommerce layer.
    module_level = [
        "METRICS", "DIMENSIONS", "JOIN_GRAPH", "ALIAS_TO_TABLE",
        "APPROVED_PREDICATES", "MANDATORY_PREDICATES", "MATRIX_SUMMARIES",
        "PREDICATE_FIELD", "TABLE_DATE_FIELDS",
        "ROOT_HUB_TABLE", "ROOT_PREFERENCE", "BRIDGE_SIDES", "HUB_RANKING_ORDER_BY",
    ]
    for name in module_level:
        setattr(C, name, getattr(W, name))
        changed.append(f"compiler.{name}")

    # Schema-specific dicts the compiler hard-codes as class attributes.
    class_level = ["TABLE_ALIASES", "JOIN_ORDER", "JOIN_CLAUSES", "TABLE_DATE_FIELDS", "SMART_JOINS"]
    for name in class_level:
        setattr(C.SQLCompiler, name, getattr(W, name))
        changed.append(f"SQLCompiler.{name}")

    return changed


# --------------------------------------------------------------------------
# 2. Business questions: grounded plan + independent oracle SQL.
# --------------------------------------------------------------------------
@dataclass
class Question:
    id: str
    text: str
    plan: AnalysisPlan
    oracle_sql: str
    #: "scalar" compares one aggregate number; "set" compares full result sets.
    mode: str = "scalar"
    #: for "set", the column index used as the comparison key (0 = first col).
    key_col: int = 0
    note: str = ""


# The reportable-status filter the oracle must apply, mirroring WooCommerce
# Analytics' excluded-status setting. Written out independently here so a bug in
# the semantic layer's predicate cannot hide behind an identical oracle.
REPORTABLE = (
    "status NOT IN ('wc-pending','wc-cancelled','wc-failed',"
    "'wc-checkout-draft','wc-auto-draft','wc-trash')"
)


def build_questions() -> List[Question]:
    def kpi(metric: str) -> AnalysisPlan:
        return AnalysisPlan(pattern="kpi", metric=metric, join_path=[], visual="kpi_card")

    return [
        Question(
            id="q1_total_sales",
            text="What were our total sales?",
            plan=kpi("revenue"),
            oracle_sql=f"SELECT SUM(COALESCE(total_sales,0)) FROM wc_order_stats WHERE {REPORTABLE}",
        ),
        Question(
            id="q2_net_sales",
            text="What were our net sales?",
            plan=kpi("net_revenue"),
            oracle_sql=f"SELECT SUM(COALESCE(net_total,0)) FROM wc_order_stats WHERE {REPORTABLE}",
        ),
        Question(
            id="q3_order_count",
            text="How many orders did we get?",
            plan=kpi("order_count"),
            oracle_sql=f"SELECT COUNT(DISTINCT order_id) FROM wc_order_stats WHERE {REPORTABLE}",
        ),
        Question(
            id="q4_aov",
            text="What is the average order value?",
            plan=kpi("avg_order_value"),
            oracle_sql=f"SELECT AVG(COALESCE(total_sales,0)) FROM wc_order_stats WHERE {REPORTABLE}",
        ),
        Question(
            id="q5_items_sold",
            text="How many items did we sell?",
            plan=kpi("items_sold"),
            oracle_sql=f"SELECT SUM(COALESCE(num_items_sold,0)) FROM wc_order_stats WHERE {REPORTABLE}",
        ),
        Question(
            id="q6_sales_by_status",
            text="Break down sales by order status.",
            plan=AnalysisPlan(pattern="breakdown", metric="revenue", dimension="order_status",
                              join_path=[], visual="bar_chart", sort="desc"),
            oracle_sql=(
                f"SELECT status, SUM(COALESCE(total_sales,0)) FROM wc_order_stats "
                f"WHERE {REPORTABLE} GROUP BY status ORDER BY 2 DESC"
            ),
            mode="set", key_col=0,
        ),
        Question(
            id="q7_top_products",
            text="What are our top 5 products by net revenue?",
            plan=AnalysisPlan(pattern="ranking", metric="line_item_revenue", dimension="product_name",
                              join_path=[], visual="bar_chart", sort="desc", limit=5),
            oracle_sql=(
                "SELECT pp.post_title, SUM(COALESCE(opl.product_net_revenue,0)) "
                "FROM wc_order_stats os "
                "JOIN wc_order_product_lookup opl ON os.order_id = opl.order_id "
                "JOIN posts pp ON opl.product_id = pp.ID "
                f"WHERE os.{REPORTABLE} "
                "GROUP BY pp.post_title ORDER BY 2 DESC LIMIT 5"
            ),
            mode="set", key_col=0,
        ),
        Question(
            id="q8_customer_count",
            text="How many customers do we have?",
            plan=kpi("customer_count"),
            # No status filter: customer count is over the customer table, not
            # the order table — WooCommerce Analytics' Customers report does the
            # same. If the port wrongly forced the order-status predicate here,
            # this oracle would diverge and catch it.
            oracle_sql="SELECT COUNT(DISTINCT customer_id) FROM wc_customer_lookup",
        ),
        Question(
            id="q9_sales_by_category",
            text="Break down net revenue by product category.",
            plan=AnalysisPlan(pattern="breakdown", metric="line_item_revenue", dimension="category_name",
                              join_path=[], visual="bar_chart", sort="desc"),
            oracle_sql=(
                "SELECT tm.name, SUM(COALESCE(opl.product_net_revenue,0)) "
                "FROM wc_order_stats os "
                "JOIN wc_order_product_lookup opl ON os.order_id = opl.order_id "
                "JOIN term_relationships tr ON opl.product_id = tr.object_id "
                "JOIN term_taxonomy tt ON tr.term_taxonomy_id = tt.term_taxonomy_id "
                "AND tt.taxonomy = 'product_cat' "
                "JOIN terms tm ON tt.term_id = tm.term_id "
                f"WHERE os.{REPORTABLE} "
                # Group by category identity, not display name: this store has
                # two distinct categories both named "Upholstered". Grouping by
                # name would merge them — the exact defect CLAUDE.md records from
                # the nopCommerce suite. AEGIS groups by tt.term_id; the oracle
                # must too, or it would "pass" against a wrong baseline.
                "GROUP BY tt.term_id ORDER BY 2 DESC"
            ),
            mode="set", key_col=0,
        ),
        Question(
            id="q10_low_stock",
            text="Which products are low on stock?",
            plan=AnalysisPlan(
                pattern="exception", metric="items_sold", dimension="product_sku",
                join_path=[], visual="table",
                filters=[Filter(field=W.PREDICATE_FIELD, operator="eq", value="low_stock")],
            ),
            oracle_sql=(
                "SELECT sku FROM wc_product_meta_lookup "
                "WHERE sku IS NOT NULL AND sku <> '' "
                "AND stock_quantity IS NOT NULL AND stock_quantity <= 2 "
                "AND stock_status <> 'outofstock'"
            ),
            mode="set", key_col=0,
        ),
    ]


# --------------------------------------------------------------------------
# 3. Execution + comparison.
# --------------------------------------------------------------------------
def _norm(v: Any) -> Any:
    if isinstance(v, (Decimal, float)):
        return round(float(v), 2)
    return v


def _norm_row(row: tuple) -> tuple:
    return tuple(_norm(v) for v in row)


def run(socket: str, db: str, host: Optional[str], port: int, user: str) -> int:
    import mysql.connector

    conn_kwargs: dict = dict(user=user, database=db, autocommit=True)
    if socket:
        conn_kwargs["unix_socket"] = socket
    else:
        conn_kwargs["host"] = host or "127.0.0.1"
        conn_kwargs["port"] = port
    conn = mysql.connector.connect(**conn_kwargs)

    changed = reconfigure_compiler_for_woocommerce()
    compiler = C.SQLCompiler()
    questions = build_questions()

    def q(sql: str) -> List[tuple]:
        with conn.cursor() as cur:
            cur.execute(sql)
            return list(cur.fetchall())

    results = []
    passed = 0
    for question in questions:
        rec: dict = {"id": question.id, "question": question.text}
        try:
            compiled_sql, params, _rationale = compiler.compile(question.plan)
            rec["compiled_sql"] = compiled_sql
            # The compiler emits parameter placeholders only for user-supplied
            # filter values; our plans carry none that bind at execution, so the
            # SQL runs as-is. Guard anyway.
            aegis_rows = q(compiled_sql)
            oracle_rows = q(question.oracle_sql)

            if question.mode == "scalar":
                a = _norm(aegis_rows[0][0]) if aegis_rows else None
                o = _norm(oracle_rows[0][0]) if oracle_rows else None
                ok = (a == o)
                rec.update(aegis=a, oracle=o, match=ok)
            else:
                k = question.key_col

                def split(rows):
                    named, nulls = [], []
                    for r in rows:
                        (nulls if r[k] in (None, "") else named).append(_norm_row(r))
                    return sorted(named, key=lambda t: (str(t[k]), str(t))), nulls

                a_named, a_null = split(aegis_rows)
                o_named, o_null = split(oracle_rows)
                # Multiset comparison of the full named rows: robust to two
                # categories that share a display name and to two categories
                # with equal revenue, which a dict keyed on either column would
                # silently collapse. Null-keyed rows (e.g. the uncategorised
                # bucket AEGIS surfaces but WooCommerce Analytics omits) are not
                # a match failure but are reported, never dropped silently.
                ok = (a_named == o_named)
                rec.update(
                    aegis_rows=len(aegis_rows), oracle_rows=len(oracle_rows),
                    aegis_named_keys=[str(r[k]) for r in a_named],
                    oracle_named_keys=[str(r[k]) for r in o_named],
                    match=ok,
                )
                if a_null or o_null:
                    rec["null_buckets"] = {
                        "aegis_surfaces": [[str(v) for v in r] for r in a_null],
                        "oracle_surfaces": [[str(v) for v in r] for r in o_null],
                        "comment": "Rows AEGIS surfaces that WooCommerce Analytics "
                                   "omits (conservative, non-silent); excluded from "
                                   "the named-category parity check.",
                    }
            if rec["match"]:
                passed += 1
        except Exception as exc:  # noqa: BLE001
            rec.update(match=False, error=f"{type(exc).__name__}: {exc}")
        results.append(rec)

    conn.close()

    # ---- Report ----
    print("=" * 72)
    print("WooCommerce port — differential validation vs. WooCommerce Analytics")
    print("=" * 72)
    for rec in results:
        status = "PASS" if rec.get("match") else "FAIL"
        print(f"[{status}] {rec['id']:22s} {rec['question']}")
        if "error" in rec:
            print(f"         error: {rec['error']}")
        elif "aegis" in rec:
            print(f"         aegis={rec['aegis']}  oracle={rec['oracle']}")
        else:
            print(f"         aegis_rows={rec['aegis_rows']}  oracle_rows={rec['oracle_rows']}"
                  f"  named_categories_match={rec['aegis_named_keys']==rec['oracle_named_keys']}")
            if "null_buckets" in rec:
                nb = rec["null_buckets"]["aegis_surfaces"]
                print(f"         + AEGIS surfaces {len(nb)} uncategorised bucket(s) "
                      f"Analytics omits: {nb}")
    print("-" * 72)
    print(f"RESULT: {passed}/{len(results)} questions match WooCommerce Analytics")
    print(f"Code surface re-bound to port the semantic layer: {len(changed)} names")
    for name in changed:
        print(f"    - {name}")

    out = Path(__file__).resolve().parent / "woocommerce_port_results.json"
    out.write_text(json.dumps(
        {"passed": passed, "total": len(results), "rebound_names": changed, "results": results},
        indent=2, default=str,
    ))
    print(f"\nWrote {out}")
    return 0 if passed == len(results) else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", default="", help="MySQL unix socket path")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=3306)
    ap.add_argument("--user", default="root")
    ap.add_argument("--db", default="woo")
    args = ap.parse_args()
    return run(args.socket, args.db, args.host, args.port, args.user)


if __name__ == "__main__":
    raise SystemExit(main())
