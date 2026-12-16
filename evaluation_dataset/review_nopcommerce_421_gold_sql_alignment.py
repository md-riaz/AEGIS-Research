"""Static end-to-end Gold SQL Semantic Alignment Evaluation.

This evaluates the SQL emitted in the recorded *live* 500-question run against
separately authored reference SQL for the target intent of every supported
prompt that reached execution.  It does not execute either SQL statement and
therefore makes no claim about result-set equality or database-output accuracy.

The evaluator is intentionally conservative: it checks the required business
semantics visible in SQL (metric, grain, dimension, time window, predicates,
ranking/limit).  The documented manual adjudications cover every parser-slot
mismatch that nevertheless produced SQL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evaluation_dataset" / "nopcommerce_500_natural_questions.json"
LIVE = ROOT / "evaluation_dataset" / "nopcommerce_500_live_benchmark_results.json"
GOLD = ROOT / "evaluation_dataset" / "nopcommerce_425_gold_sql_references.json"
OUT = ROOT / "evaluation_dataset" / "nopcommerce_421_end_to_end_gold_sql_alignment.json"

# These are the only live parser-slot mismatches judged semantically equivalent
# after inspecting their emitted SQL against the separately authored reference.
# A disagreement in model metadata alone is not a pass: each reason identifies
# the SQL property that preserves the target business meaning.
EQUIVALENT_MISMATCHES = {
    "NQ297": "Parser used order_month rather than a monthly time token; emitted SQL groups net revenue by YYYY-MM.",
    "NQ299": "Parser used order_month rather than a monthly time token; emitted SQL groups unique order count by YYYY-MM.",
    "NQ301": "Parser used order_month rather than a monthly time token; emitted SQL groups average order value by YYYY-MM.",
    "NQ303": "Parser used order_month rather than a monthly time token; emitted SQL groups refunded amount by YYYY-MM.",
    "NQ305": "Parser used order_month rather than a monthly time token; emitted SQL groups discounts by YYYY-MM.",
    "NQ307": "Parser used order_month rather than a monthly time token; emitted SQL groups shipping cost by YYYY-MM.",
    "NQ321": "Parser expressed Pending as a status label instead of the predicate key; emitted SQL constrains OrderStatusId = 10.",
}

# Every remaining executed parser mismatch is a semantic mismatch.  This map is
# deliberately explicit so readers can audit the numerator rather than infer it
# from a permissive similarity score.
KNOWN_MISMATCH_REASONS = {
    "NQ160": "Lists individual order IDs instead of aggregating order count by billing country.",
    "NQ295": "Emits a daily trend where the request and reference require monthly buckets.",
    "NQ309": "Emits a daily customer-registration trend where the reference requires monthly buckets.",
    "NQ311": "Returns customer names instead of the requested email identity.",
    "NQ312": "Returns customer names and omits the requested top-10 limit.",
    "NQ314": "Omits the requested top-10 limit.",
    "NQ316": "Omits the requested top-10 limit.",
    "NQ320": "Filters payment status Refunded rather than orders with RefundedAmount > 0.",
    "NQ323": "Returns order ID instead of the requested order number.",
    "NQ324": "Omits the requested top-5 limit.",
}
for number in range(256, 295, 2):
    KNOWN_MISMATCH_REASONS[f"NQ{number}"] = "Omits the requested top-10 limit; SQL returns the top 100 instead."

METRIC_MARKERS = {
    "revenue": "SUM(COALESCE(o.OrderTotal, 0))",
    "net_revenue": "COALESCE(o.RefundedAmount, 0)",
    "order_count": "COUNT(DISTINCT o.Id)",
    "avg_order_value": "AVG(COALESCE(o.OrderTotal, 0))",
    "customer_count": "COUNT(DISTINCT cu.Id)",
    "refund_amount": "SUM(o.RefundedAmount)",
    "refund_count": "COUNT(DISTINCT CASE WHEN o.RefundedAmount > 0 THEN o.Id END)",
    "discount_amount": "SUM(o.OrderDiscount)",
    "shipping_cost": "SUM(o.OrderShippingExclTax)",
    "tax_amount": "SUM(o.OrderTax)",
    "shipment_count": "COUNT(DISTINCT sh.Id)",
    "line_item_revenue": "SUM(oi.PriceExclTax)",
    "item_quantity": "SUM(COALESCE(oi.Quantity, 0))",
    "line_item_profit": "COALESCE(oi.OriginalProductCost, 0) * COALESCE(oi.Quantity, 0)",
    "line_item_profit_margin": "NULLIF(SUM(COALESCE(oi.PriceExclTax, 0)), 0)",
    "line_item_discount": "SUM(oi.DiscountAmountExclTax)",
    "search_term_count": "COUNT(*)",
}
DIMENSION_MARKERS = {
    "order_status": "o.OrderStatusId",
    "payment_status": "o.PaymentStatusId",
    "shipping_status": "o.ShippingStatusId",
    "payment_method": "o.PaymentMethodSystemName",
    "shipping_method": "o.ShippingMethod",
    "currency_code": "o.CustomerCurrencyCode",
    "country_name": "co.Name",
    "billing_city": "addr.City",
    "store_name": "st.Name",
    "product_name": "p.Name",
    "product_sku": "p.Sku",
    "customer_email": "cu.Email",
    "order_date": "o.CreatedOnUtc",
    "customer_registration_date": "cu.CreatedOnUtc",
    "order_id": "o.Id",
    "order_number": "o.CustomOrderNumber",
    "search_keyword": "sterm.Keyword",
    "category_name": "c.Name",
    "manufacturer_name": "mf.Name",
}
TIME_MARKERS = {
    "today": "INTERVAL 1 DAY",
    "yesterday": "CAST(UTC_TIMESTAMP() AS DATE) - INTERVAL 1 DAY",
    "this week": "INTERVAL WEEKDAY(UTC_TIMESTAMP()) DAY",
    "last week": "- INTERVAL 1 WEEK",
    "this month": "DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01')",
    "last month": "DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01') - INTERVAL 1 MONTH",
    "this year": "MAKEDATE(YEAR(UTC_TIMESTAMP()), 1)",
    "last 30 days": "INTERVAL 30 DAY",
    "last 90 days": "INTERVAL 90 DAY",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def static_checks(intent: dict[str, Any], sql: str) -> list[str]:
    """Return missing required semantic markers for a target intent."""
    missing: list[str] = []
    metric = intent.get("metric_term")
    dim = intent.get("dimension_term")
    klass = intent["intent_class"]

    if metric and METRIC_MARKERS.get(metric) not in sql:
        missing.append(f"metric:{metric}")
    if dim and DIMENSION_MARKERS.get(dim) not in sql:
        missing.append(f"dimension:{dim}")
    if metric not in {"search_term_count", "shipment_count"} and dim != "search_keyword" and "Deleted = 0" not in sql:
        missing.append("mandatory_soft_delete")

    time = intent.get("time_term")
    if time == "monthly":
        if "DATE_FORMAT(" not in sql:
            missing.append("monthly_bucket")
    elif time and TIME_MARKERS.get(time) not in sql:
        missing.append(f"time:{time}")

    if klass == "ranking":
        if "ORDER BY value desc" not in sql:
            missing.append("ranking_order")
        if f"LIMIT {intent.get('limit')}" not in sql:
            missing.append(f"ranking_limit:{intent.get('limit')}")
    if klass in {"segment", "trend"} and dim and "GROUP BY" not in sql:
        missing.append("grouping")
    if klass == "tabular":
        filters = intent.get("filters", [])
        if dim == "order_number" and "o.CustomOrderNumber" not in sql:
            missing.append("order_number_projection")
        if filters and filters[0]["field"] == "refund_amount" and "o.RefundedAmount >" not in sql:
            missing.append("refund_amount_filter")
        if filters and filters[0]["field"] == "pending" and "o.OrderStatusId = 10" not in sql:
            missing.append("pending_order_filter")
        if filters and filters[0]["field"] == "low stock" and "p.MinStockQuantity" not in sql:
            missing.append("low_stock_predicate")
        if filters and filters[0]["field"] == "product_stock" and "p.StockQuantity <" not in sql:
            missing.append("product_stock_filter")
        if filters and filters[0]["field"] == "product_price" and "p.Price >" not in sql:
            missing.append("product_price_filter")
    return missing


def review(target: dict[str, Any], live: dict[str, Any]) -> tuple[str, str, list[str]]:
    question_id = live["id"]
    if question_id in EQUIVALENT_MISMATCHES:
        return "aligned", EQUIVALENT_MISMATCHES[question_id], []
    if question_id in KNOWN_MISMATCH_REASONS:
        return "mismatch", KNOWN_MISMATCH_REASONS[question_id], []
    checks = static_checks(target, live["sql"])
    if checks:
        return "mismatch", "Static gold-SQL requirement(s) missing: " + ", ".join(checks), checks
    return "aligned", "Target intent matched and emitted SQL satisfies the static gold semantic requirements.", []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", default=str(OUT))
    args = parser.parse_args()

    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    gold = json.loads(GOLD.read_text(encoding="utf-8"))
    live = json.loads(LIVE.read_text(encoding="utf-8"))
    targets = {item["id"]: item for item in dataset["questions"] if item["expected_outcome"] == "answer"}
    gold_by_id = {item["id"]: item for item in gold["references"]}
    if len(targets) != 425 or set(targets) != set(gold_by_id):
        raise SystemExit("Gold reference set does not cover exactly the 425 supported corpus IDs.")

    rows = []
    for record in live["results"]:
        target = targets.get(record["id"])
        if not target:
            continue
        if not record.get("executed"):
            rows.append({
                "id": record["id"], "prompt": record["prompt"],
                "status": "not_generated", "reason": record.get("message") or record.get("error"),
                "target_intent": target["intent"], "parsed_intent": record.get("parsed_intent", {}),
                "gold_sql": gold_by_id[record["id"]]["gold_sql"], "aegis_sql": record.get("sql", ""),
            })
            continue
        status, reason, checks = review(target["intent"], record)
        rows.append({
            "id": record["id"], "prompt": record["prompt"], "status": status,
            "reason": reason, "static_missing_requirements": checks,
            "target_intent": target["intent"], "parsed_intent": record.get("parsed_intent", {}),
            "intent_exact": record.get("intent_exact"),
            "gold_sql": gold_by_id[record["id"]]["gold_sql"], "aegis_sql": record["sql"],
        })

    generated = [row for row in rows if row["status"] != "not_generated"]
    aligned = [row for row in generated if row["status"] == "aligned"]
    mismatches = [row for row in generated if row["status"] == "mismatch"]
    not_generated = [row for row in rows if row["status"] == "not_generated"]
    payload = {
        "title": "End-to-End Gold SQL Semantic Alignment Evaluation",
        "method": "author_led_static_semantic_alignment_of_recorded_live_AEGIS_SQL",
        "claim_boundary": "Assesses the 421 SQL statements that were actually generated and executed in the recorded live run against separately authored gold reference SQL. It does not execute gold SQL, compare database rows, establish returned-value correctness, or constitute external independent validation.",
        "denominators": {
            "supported_in_corpus": 425,
            "live_sql_generated_and_executed": len(generated),
            "not_generated_by_live_pipeline": len(not_generated),
        },
        "metrics": {
            "gold_sql_semantic_alignment": {"n": len(aligned), "of": len(generated), "value": round(len(aligned) / len(generated) * 100, 1)},
            "gold_sql_semantic_mismatch": {"n": len(mismatches), "of": len(generated), "value": round(len(mismatches) / len(generated) * 100, 1)},
        },
        "provenance": {
            "dataset_sha256": sha256(DATASET),
            "live_results_sha256": sha256(LIVE),
            "gold_references_sha256": sha256(GOLD),
            "gold_reference_method": gold["method"],
        },
        "results": rows,
    }
    Path(args.json).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Gold SQL semantic alignment: {len(aligned)}/{len(generated)} ({payload['metrics']['gold_sql_semantic_alignment']['value']}%)")
    print(f"Not generated in live pipeline: {len(not_generated)}/425")
    print(f"Wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
