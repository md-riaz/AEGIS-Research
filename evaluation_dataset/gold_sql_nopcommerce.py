"""Author-led reference SQL renderer for the 425 supported nopCommerce prompts.

This module is deliberately separate from AEGIS's compiler.  It imports no
AEGIS server module and contains its own transcription of the fixture's
business definitions, joins, time windows, and ordering rules.  It is a static
reference-SQL artifact for semantic-alignment review, not a database executor.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


# Author-led reference definitions.  Do not import semantic_layer.py here.
METRICS = {
    "revenue": ("SUM(COALESCE(o.OrderTotal, 0))", "Order"),
    "net_revenue": ("SUM(COALESCE(o.OrderTotal, 0) - COALESCE(o.RefundedAmount, 0))", "Order"),
    "order_count": ("COUNT(DISTINCT o.Id)", "Order"),
    "avg_order_value": ("AVG(COALESCE(o.OrderTotal, 0))", "Order"),
    "customer_count": ("COUNT(DISTINCT cu.Id)", "Customer"),
    "refund_amount": ("SUM(COALESCE(o.RefundedAmount, 0))", "Order"),
    "refund_count": ("COUNT(DISTINCT CASE WHEN o.RefundedAmount > 0 THEN o.Id END)", "Order"),
    "discount_amount": ("SUM(COALESCE(o.OrderDiscount, 0))", "Order"),
    "shipping_cost": ("SUM(COALESCE(o.OrderShippingExclTax, 0))", "Order"),
    "tax_amount": ("SUM(COALESCE(o.OrderTax, 0))", "Order"),
    "shipment_count": ("COUNT(DISTINCT sh.Id)", "Shipment"),
    "line_item_revenue": ("SUM(COALESCE(oi.PriceExclTax, 0))", "OrderItem"),
    "item_quantity": ("SUM(COALESCE(oi.Quantity, 0))", "OrderItem"),
    "line_item_profit": (
        "SUM(COALESCE(oi.PriceExclTax, 0) - COALESCE(oi.OriginalProductCost, 0) * COALESCE(oi.Quantity, 0))",
        "OrderItem",
    ),
    "line_item_profit_margin": (
        "SUM(COALESCE(oi.PriceExclTax, 0) - COALESCE(oi.OriginalProductCost, 0) * COALESCE(oi.Quantity, 0)) / NULLIF(SUM(COALESCE(oi.PriceExclTax, 0)), 0)",
        "OrderItem",
    ),
    "line_item_discount": ("SUM(COALESCE(oi.DiscountAmountExclTax, 0))", "OrderItem"),
    "search_term_count": ("COUNT(*)", "SearchTerm"),
}

DIMENSIONS = {
    "order_status": ("CASE o.OrderStatusId WHEN 10 THEN 'Pending' WHEN 20 THEN 'Processing' WHEN 30 THEN 'Complete' WHEN 40 THEN 'Cancelled' ELSE 'Unknown' END", "o.OrderStatusId", "Order"),
    "payment_status": ("CASE o.PaymentStatusId WHEN 10 THEN 'Pending' WHEN 20 THEN 'Authorized' WHEN 30 THEN 'Paid' WHEN 35 THEN 'PartiallyRefunded' WHEN 40 THEN 'Refunded' WHEN 50 THEN 'Voided' ELSE 'Unknown' END", "o.PaymentStatusId", "Order"),
    "shipping_status": ("CASE o.ShippingStatusId WHEN 10 THEN 'Not Required' WHEN 20 THEN 'Not Yet Shipped' WHEN 30 THEN 'Shipped' WHEN 40 THEN 'Delivered' WHEN 50 THEN 'Partially Shipped' ELSE 'Unknown' END", "o.ShippingStatusId", "Order"),
    "payment_method": ("o.PaymentMethodSystemName", "o.PaymentMethodSystemName", "Order"),
    "shipping_method": ("o.ShippingMethod", "o.ShippingMethod", "Order"),
    "currency_code": ("o.CustomerCurrencyCode", "o.CustomerCurrencyCode", "Order"),
    "country_name": ("co.Name", "addr.CountryId, co.Name", "Country"),
    "billing_city": ("addr.City", "addr.City", "Address"),
    "store_name": ("st.Name", "st.Id, st.Name", "Store"),
    "product_name": ("p.Name", "p.Id, p.Name", "Product"),
    "product_sku": ("p.Sku", "p.Id, p.Sku", "Product"),
    "customer_email": ("cu.Email", "cu.Id, cu.Email", "Customer"),
    "order_date": ("CAST(o.CreatedOnUtc AS DATE)", "CAST(o.CreatedOnUtc AS DATE)", "Order"),
    "order_month": ("DATE_FORMAT(o.CreatedOnUtc, '%Y-%m')", "DATE_FORMAT(o.CreatedOnUtc, '%Y-%m')", "Order"),
    "customer_registration_date": ("CAST(cu.CreatedOnUtc AS DATE)", "CAST(cu.CreatedOnUtc AS DATE)", "Customer"),
    "order_id": ("o.Id", "o.Id", "Order"),
    "order_number": ("o.CustomOrderNumber", "o.Id, o.CustomOrderNumber", "Order"),
    "search_keyword": ("sterm.Keyword", "sterm.Keyword", "SearchTerm"),
    "category_name": ("c.Name", "c.Id, c.Name", "Category"),
    "manufacturer_name": ("mf.Name", "mf.Id, mf.Name", "Manufacturer"),
}

TIME_PREDICATES = {
    "today": "o.CreatedOnUtc >= CAST(UTC_TIMESTAMP() AS DATE) AND o.CreatedOnUtc < CAST(UTC_TIMESTAMP() AS DATE) + INTERVAL 1 DAY",
    "yesterday": "o.CreatedOnUtc >= CAST(UTC_TIMESTAMP() AS DATE) - INTERVAL 1 DAY AND o.CreatedOnUtc < CAST(UTC_TIMESTAMP() AS DATE)",
    "this week": "o.CreatedOnUtc >= DATE_SUB(CAST(UTC_TIMESTAMP() AS DATE), INTERVAL WEEKDAY(UTC_TIMESTAMP()) DAY) AND o.CreatedOnUtc < DATE_SUB(CAST(UTC_TIMESTAMP() AS DATE), INTERVAL WEEKDAY(UTC_TIMESTAMP()) DAY) + INTERVAL 1 WEEK",
    "last week": "o.CreatedOnUtc >= DATE_SUB(CAST(UTC_TIMESTAMP() AS DATE), INTERVAL WEEKDAY(UTC_TIMESTAMP()) DAY) - INTERVAL 1 WEEK AND o.CreatedOnUtc < DATE_SUB(CAST(UTC_TIMESTAMP() AS DATE), INTERVAL WEEKDAY(UTC_TIMESTAMP()) DAY)",
    "this month": "o.CreatedOnUtc >= DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01') AND o.CreatedOnUtc < DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01') + INTERVAL 1 MONTH",
    "last month": "o.CreatedOnUtc >= DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01') - INTERVAL 1 MONTH AND o.CreatedOnUtc < DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01')",
    "this year": "o.CreatedOnUtc >= MAKEDATE(YEAR(UTC_TIMESTAMP()), 1) AND o.CreatedOnUtc < MAKEDATE(YEAR(UTC_TIMESTAMP()), 1) + INTERVAL 1 YEAR",
    "last 30 days": "o.CreatedOnUtc >= DATE_SUB(UTC_TIMESTAMP(), INTERVAL 30 DAY)",
    "last 90 days": "o.CreatedOnUtc >= DATE_SUB(UTC_TIMESTAMP(), INTERVAL 90 DAY)",
}


def _from_and_joins(metric_table: str, dimension_table: str | None) -> tuple[str, list[str], list[str]]:
    tables = {metric_table, dimension_table} - {None}
    where: list[str] = []
    if "SearchTerm" in tables:
        return "`SearchTerm` sterm", [], []
    if "Customer" in tables and tables <= {"Customer"}:
        return "`Customer` cu", [], ["cu.Deleted = 0"]
    if "Shipment" in tables:
        joins = ["INNER JOIN `Shipment` sh ON o.Id = sh.OrderId"]
    else:
        joins = []
    if "OrderItem" in tables or tables & {"Product", "Category", "Manufacturer"}:
        joins += ["INNER JOIN `OrderItem` oi ON o.Id = oi.OrderId"]
    if tables & {"Product", "Category", "Manufacturer"}:
        joins += ["INNER JOIN `Product` p ON oi.ProductId = p.Id"]
        where.append("p.Deleted = 0")
    if "Category" in tables:
        joins += ["INNER JOIN `Product_Category_Mapping` pcm ON p.Id = pcm.ProductId", "INNER JOIN `Category` c ON pcm.CategoryId = c.Id"]
    if "Manufacturer" in tables:
        joins += ["INNER JOIN `Product_Manufacturer_Mapping` pmm ON p.Id = pmm.ProductId", "INNER JOIN `Manufacturer` mf ON pmm.ManufacturerId = mf.Id"]
    if "Customer" in tables:
        joins += ["INNER JOIN `Customer` cu ON o.CustomerId = cu.Id"]
        where.append("cu.Deleted = 0")
    if "Address" in tables or "Country" in tables:
        joins += ["INNER JOIN `Address` addr ON o.BillingAddressId = addr.Id"]
    if "Country" in tables:
        joins += ["INNER JOIN `Country` co ON addr.CountryId = co.Id"]
    if "Store" in tables:
        joins += ["INNER JOIN `Store` st ON o.StoreId = st.Id"]
    where.insert(0, "o.Deleted = 0")
    return "`Order` o", joins, where


def _time_predicate(intent: dict[str, Any], metric: str, dimension: str | None) -> str | None:
    time = intent.get("time_term")
    if time == "monthly":
        return None
    predicate = TIME_PREDICATES.get(time)
    if not predicate:
        return None
    if metric == "customer_count" and (dimension is None or dimension == "customer_registration_date"):
        return predicate.replace("o.CreatedOnUtc", "cu.CreatedOnUtc")
    return predicate


def _listing(intent: dict[str, Any]) -> tuple[str, dict[str, Any], str]:
    dim = intent["dimension_term"]
    filters = intent.get("filters", [])
    if dim == "product_name":
        select = "p.Id AS id, p.Name AS label, p.StockQuantity AS stock_quantity, p.Price AS price"
        base = "FROM `Product` p"
        where = ["p.Deleted = 0"]
        for filt in filters:
            if filt["field"] == "low stock":
                where += ["p.ManageInventoryMethodId = 1", "(CASE WHEN p.UseMultipleWarehouses = 1 THEN (SELECT COALESCE(SUM(pwi.StockQuantity - pwi.ReservedQuantity), 0) FROM `ProductWarehouseInventory` pwi WHERE pwi.ProductId = p.Id) ELSE p.StockQuantity END) <= p.MinStockQuantity", "p.ProductTypeId <> 10"]
            elif filt["field"] == "product_stock":
                where.append("p.StockQuantity < @p0")
            elif filt["field"] == "product_price":
                where.append("p.Price > @p0")
        return f"SELECT {select}\n{base}\nWHERE " + "\n  AND ".join(where) + "\nORDER BY p.Id ASC\nLIMIT 100", {"p0": filters[0]["value"]} if filters and filters[0]["field"] != "low stock" else {}, "listing_product"
    if dim == "customer_email":
        return "SELECT cu.Id AS id, cu.Email AS label\nFROM `Customer` cu\nWHERE cu.Deleted = 0\n  AND cu.CreatedOnUtc >= DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01')\n  AND cu.CreatedOnUtc < DATE_FORMAT(UTC_TIMESTAMP(), '%Y-%m-01') + INTERVAL 1 MONTH\nORDER BY cu.Id ASC\nLIMIT 100", {}, "listing_customer_registration"
    if dim == "order_number":
        return "SELECT o.Id AS id, o.CustomOrderNumber AS label\nFROM `Order` o\nWHERE o.Deleted = 0\nORDER BY o.CreatedOnUtc DESC, o.Id DESC\nLIMIT 5", {}, "listing_latest_orders"
    # Order id listing / pending / refunded.
    filt = filters[0] if filters else {}
    if filt.get("field") == "pending":
        condition = "o.OrderStatusId = 10"
        params = {}
    else:
        condition = "o.RefundedAmount > @p0"
        params = {"p0": filt.get("value", 0)}
    return f"SELECT o.Id AS id\nFROM `Order` o\nWHERE o.Deleted = 0\n  AND {condition}\nORDER BY o.Id ASC\nLIMIT 100", params, "listing_order"


def render(intent: dict[str, Any]) -> dict[str, Any]:
    """Render one manually specified reference SQL query and its review signature."""
    klass = intent["intent_class"]
    metric = intent.get("metric_term")
    dimension = intent.get("dimension_term")
    if klass == "tabular":
        sql, params, family = _listing(intent)
        return {"sql": sql, "params": params, "family": family}

    expr, metric_table = METRICS[metric]
    # A timeless shipment-count request is over Shipment itself. The live
    # compiler uses an Order join only when a requested time window needs the
    # order creation date as its evaluated time anchor.
    if metric == "shipment_count" and not dimension and not intent.get("time_term"):
        return {
            "sql": "SELECT COUNT(DISTINCT sh.Id) AS value\nFROM `Shipment` sh",
            "params": {},
            "family": "scalar_aggregate",
        }
    if klass == "trend":
        # The corpus uses monthly (month bucket) and last-30-days (day bucket).
        date_field = "cu.CreatedOnUtc" if metric == "customer_count" else "o.CreatedOnUtc"
        bucket = "DATE_FORMAT(" + date_field + ", '%Y-%m')" if intent.get("time_term") == "monthly" else "CAST(" + date_field + " AS DATE)"
        base, joins, where = _from_and_joins(metric_table, "Customer" if metric == "customer_count" else "Order")
        time = _time_predicate(intent, metric, dimension)
        if time:
            where.append(time)
        return {"sql": "SELECT " + bucket + " AS label, " + expr + " AS value\nFROM " + base + ("\n" + "\n".join(joins) if joins else "") + "\nWHERE " + "\n  AND ".join(where) + "\nGROUP BY " + bucket + "\nORDER BY label ASC\nLIMIT 100", "params": {}, "family": "trend"}

    dim_table = DIMENSIONS[dimension][2] if dimension else None
    base, joins, where = _from_and_joins(metric_table, dim_table)
    time = _time_predicate(intent, metric, dimension)
    if time:
        where.append(time)
    if dimension:
        label, group, _ = DIMENSIONS[dimension]
        sql = "SELECT " + label + " AS label, " + expr + " AS value\nFROM " + base
        if joins:
            sql += "\n" + "\n".join(joins)
        sql += "\nWHERE " + "\n  AND ".join(where)
        sql += "\nGROUP BY " + group
        if klass == "ranking":
            sql += "\nORDER BY value DESC, label ASC\nLIMIT " + str(intent.get("limit") or 100)
        else:
            sql += "\nORDER BY value DESC\nLIMIT 100"
        return {"sql": sql, "params": {}, "family": "ranking" if klass == "ranking" else "grouped_aggregate"}
    sql = "SELECT " + expr + " AS value\nFROM " + base
    if joins:
        sql += "\n" + "\n".join(joins)
    sql += "\nWHERE " + "\n  AND ".join(where)
    return {"sql": sql, "params": {}, "family": "scalar_aggregate"}
