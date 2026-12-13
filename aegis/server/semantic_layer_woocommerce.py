"""WooCommerce semantic layer — a second-schema port of the AEGIS semantic layer.

This module is the *only* schema-specific artifact needed to point AEGIS at a
WooCommerce store instead of nopCommerce: it re-declares the approved metrics,
dimensions, joins and mandatory predicates against WooCommerce's HPOS +
Analytics tables, plus the three compiler-owned table constants
(``TABLE_ALIASES`` / ``JOIN_ORDER`` / ``JOIN_CLAUSES``) that the nopCommerce
build hard-codes in ``compiler.py``. The LLM parser and the safety scanner are
unchanged — the parser is vocabulary-injected from the objects declared here,
and the scanner checks generic forbidden SQL patterns.

Target tables (referenced by bare name; in the evaluation DB they are views over
the real prefixed tables):

  wc_order_stats (os)          order-grain fact: total_sales, net_total,
                               tax_total, shipping_total, num_items_sold,
                               date_created, status, customer_id
  wc_order_product_lookup (opl) item-grain fact: product_qty,
                               product_net_revenue, product_gross_revenue,
                               coupon_amount, product_id, order_id, customer_id
  wc_customer_lookup (cl)      customer dim: first_name, last_name, email,
                               country, date_registered, customer_id
  posts (pp)                   product name: ID, post_title (post_type=product)
  wc_product_meta_lookup (pml) product attrs: sku, stock_quantity, min_price,
                               average_rating, product_id
  term_relationships/taxonomy/terms (tr/tt/tm)  product_cat taxonomy
  wc_order_coupon_lookup (ocl) coupon discount per order
  wc_order_tax_lookup (otl)    tax per order

``wc_order_stats`` is the hub (the WooCommerce equivalent of nopCommerce's
``Order``). Item, product and coupon facts join through it so that the mandatory
**reportable-status** predicate below is always applied — the direct parallel to
nopCommerce's soft-delete filter, and the rule WooCommerce Analytics itself uses
when it computes sales.
"""

from __future__ import annotations

# Reuse the exact object types from the nopCommerce layer so the compiler and
# mapper see structurally identical definitions.
from .semantic_layer import Metric, Dimension, JoinPath  # noqa: F401

# --------------------------------------------------------------------------
# Grain bookkeeping (consumed by the mapper's fan-out guard)
# --------------------------------------------------------------------------

#: Item-and-finer tables: a metric bound to order grain cannot be summed across
#: a join into one of these without multiplying its own rows.
FAN_OUT_TABLES = {
    "wc_order_product_lookup", "posts", "wc_product_meta_lookup",
    "term_relationships", "term_taxonomy", "terms",
}

#: Metric binding tables at order grain or coarser.
ORDER_GRAIN_TABLES = {"wc_order_stats", "wc_customer_lookup"}

#: Hub/fact table the compiler roots the star schema on (the WooCommerce
#: equivalent of nopCommerce's ``Order``), plus the preferred root order for
#: catalogue/customer-only queries and the newest-first ordering for hub-rooted
#: rankings. The compiler reads these instead of the literal "Order".
ROOT_HUB_TABLE = "wc_order_stats"
ROOT_PREFERENCE = ["wc_order_stats", "wc_product_meta_lookup", "wc_customer_lookup", "posts"]
BRIDGE_SIDES = {
    "product": {"posts", "wc_product_meta_lookup",
                "term_relationships", "term_taxonomy", "terms"},
    "customer": {"wc_customer_lookup"},
    "hub": {"wc_order_stats", "wc_order_coupon_lookup", "wc_order_tax_lookup"},
}
HUB_RANKING_ORDER_BY = "os.date_created DESC, os.order_id DESC"

# --------------------------------------------------------------------------
# MANDATORY_PREDICATES — always applied when the table is in the join path.
# --------------------------------------------------------------------------
#: WooCommerce Analytics does not report every order. Its sales/orders figures
#: are computed over "reportable" statuses only; the default *excluded* set
#: (WooCommerce Admin Analytics settings, `woocommerce_excluded_report_order_statuses`)
#: is pending, cancelled, failed, checkout-draft, auto-draft and trash. AEGIS
#: must apply the same filter or every total silently includes cancelled and
#: failed orders — a plausible, chartable, wrong number, exactly the soft-delete
#: failure the nopCommerce port fixes with `o.Deleted = 0`. This is not a user
#: filter and not the user's to remove; the compiler appends it whenever
#: wc_order_stats is in the path.
_EXCLUDED_STATUSES = (
    "'wc-pending','wc-cancelled','wc-failed',"
    "'wc-checkout-draft','wc-auto-draft','wc-trash',"
    "'pending','cancelled','failed','checkout-draft','auto-draft','trash'"
)
MANDATORY_PREDICATES = {
    "wc_order_stats": f"os.status NOT IN ({_EXCLUDED_STATUSES})",
}

#: Date column a time window binds to when anchored on this table, or None.
TABLE_DATE_FIELDS = {
    "wc_order_stats": "os.date_created",
    "wc_customer_lookup": "cl.date_registered",
    "wc_product_meta_lookup": None,   # catalogue row, no timestamp
    "posts": "pp.post_date",
}

#: Patterns compiled as listings rather than aggregates.
LISTING_PATTERNS = {"tabular", "exception"}

# --------------------------------------------------------------------------
# METRICS
# --------------------------------------------------------------------------
METRICS = [
    Metric(
        id="revenue",
        label="Total Sales",
        description="Gross sales: sum of order totals, also called sales, gross sales, turnover or amount spent",
        sql_expr="SUM(COALESCE(os.total_sales, 0))",
        binding_table="wc_order_stats",
        default_visual="kpi_card",
        item_grain_equivalent="line_item_revenue",
        time_anchor="os.date_created",
    ),
    Metric(
        id="net_revenue",
        label="Net Sales",
        description="Net sales: order totals excluding tax, shipping and refunds, used when the user asks for net sales",
        sql_expr="SUM(COALESCE(os.net_total, 0))",
        binding_table="wc_order_stats",
        default_visual="kpi_card",
        item_grain_equivalent="line_item_revenue",
        time_anchor="os.date_created",
    ),
    Metric(
        id="order_count",
        label="Number of Orders",
        description="Total count of unique reportable orders, also called order volume",
        sql_expr="COUNT(DISTINCT os.order_id)",
        binding_table="wc_order_stats",
        time_anchor="os.date_created",
    ),
    Metric(
        id="avg_order_value",
        label="Average Order Value",
        description="Average sales per order",
        sql_expr="AVG(COALESCE(os.total_sales, 0))",
        binding_table="wc_order_stats",
        time_anchor="os.date_created",
    ),
    Metric(
        id="items_sold",
        label="Items Sold",
        description="Total number of items sold across orders, also called units sold",
        sql_expr="SUM(COALESCE(os.num_items_sold, 0))",
        binding_table="wc_order_stats",
        time_anchor="os.date_created",
    ),
    Metric(
        id="shipping_cost",
        label="Shipping Total",
        description="Total shipping charged on orders",
        sql_expr="SUM(COALESCE(os.shipping_total, 0))",
        binding_table="wc_order_stats",
        time_anchor="os.date_created",
    ),
    Metric(
        id="tax_amount",
        label="Tax Total",
        description="Total tax collected on orders",
        sql_expr="SUM(COALESCE(os.tax_total, 0))",
        binding_table="wc_order_stats",
        time_anchor="os.date_created",
    ),
    Metric(
        id="customer_count",
        label="Number of Customers",
        description="Total unique customers, also called buyers or shoppers",
        sql_expr="COUNT(DISTINCT cl.customer_id)",
        binding_table="wc_customer_lookup",
        required_joins=["wc_customer_lookup"],
        time_anchor="cl.date_registered",
    ),
    Metric(
        id="line_item_revenue",
        label="Product Net Revenue",
        description="Net revenue attributed to each product line, the item-grain measure for product and category breakdowns",
        sql_expr="SUM(COALESCE(opl.product_net_revenue, 0))",
        binding_table="wc_order_product_lookup",
        required_joins=["wc_order_product_lookup", "wc_order_stats"],
        time_anchor="os.date_created",
    ),
    Metric(
        id="line_item_gross_revenue",
        label="Product Gross Revenue",
        description="Gross revenue attributed to each product line before discounts",
        sql_expr="SUM(COALESCE(opl.product_gross_revenue, 0))",
        binding_table="wc_order_product_lookup",
        required_joins=["wc_order_product_lookup", "wc_order_stats"],
        time_anchor="os.date_created",
    ),
    Metric(
        id="item_quantity",
        label="Quantity Sold",
        description="Total quantity of product units sold, measured on the order line",
        sql_expr="SUM(COALESCE(opl.product_qty, 0))",
        binding_table="wc_order_product_lookup",
        required_joins=["wc_order_product_lookup", "wc_order_stats"],
        time_anchor="os.date_created",
    ),
    Metric(
        id="discount_amount",
        label="Total Discount",
        description="Sum of coupon discounts applied to orders",
        sql_expr="SUM(COALESCE(ocl.discount_amount, 0))",
        binding_table="wc_order_coupon_lookup",
        required_joins=["wc_order_coupon_lookup", "wc_order_stats"],
        time_anchor="os.date_created",
    ),
]

# --------------------------------------------------------------------------
# DIMENSIONS
# --------------------------------------------------------------------------
DIMENSIONS = [
    # --- product ---
    Dimension(
        id="product_name", entity="product", is_label=True,
        label="Product Name", description="Name of the product",
        sql_expr="pp.post_title", group_expr="opl.product_id",
        binding_table="posts", datatype="string",
    ),
    Dimension(
        id="product_sku", entity="product",
        label="Product SKU", description="Stock keeping unit code",
        sql_expr="pml.sku", binding_table="wc_product_meta_lookup", datatype="string",
    ),
    Dimension(
        id="product_price", entity="product",
        label="Product Price", description="Current listed price of the product",
        sql_expr="pml.min_price", binding_table="wc_product_meta_lookup", datatype="number",
    ),
    Dimension(
        id="product_stock", entity="product",
        label="Stock Level", description="Units currently in stock for the product",
        sql_expr="pml.stock_quantity", binding_table="wc_product_meta_lookup", datatype="number",
    ),
    Dimension(
        id="product_rating", entity="product",
        label="Average Rating", description="Average customer review rating of the product",
        sql_expr="pml.average_rating", binding_table="wc_product_meta_lookup", datatype="number",
    ),
    # --- category ---
    Dimension(
        id="category_name", entity="category", is_label=True,
        label="Category", description="Product category name",
        sql_expr="tm.name", group_expr="tt.term_id",
        binding_table="terms", datatype="string",
        required_joins=["term_relationships", "term_taxonomy", "terms"],
    ),
    # --- customer ---
    Dimension(
        id="customer_name", entity="customer", is_label=True,
        label="Customer Name", description="Full name of the customer",
        sql_expr="CONCAT(cl.first_name, ' ', cl.last_name)", group_expr="cl.customer_id",
        binding_table="wc_customer_lookup", datatype="string",
    ),
    Dimension(
        id="customer_email", entity="customer",
        label="Customer Email", description="Email address of the customer",
        sql_expr="cl.email", binding_table="wc_customer_lookup", datatype="string",
    ),
    Dimension(
        id="customer_country", entity="customer",
        label="Country", description="Customer country code",
        sql_expr="cl.country", binding_table="wc_customer_lookup", datatype="string",
    ),
    # --- order ---
    Dimension(
        id="order_status", entity="order",
        label="Order Status", description="Order status (completed, processing, …)",
        sql_expr="os.status", binding_table="wc_order_stats", datatype="string",
    ),
    Dimension(
        id="order_id", entity="order", is_label=True,
        label="Order ID", description="Unique order identifier",
        sql_expr="os.order_id", binding_table="wc_order_stats", datatype="number",
    ),
    Dimension(
        id="order_date", entity="order",
        label="Order Date", description="Calendar date the order was created",
        sql_expr="DATE(os.date_created)", binding_table="wc_order_stats", datatype="date",
    ),
    Dimension(
        id="order_month", entity="order",
        label="Order Month", description="Year-month the order was created",
        sql_expr="DATE_FORMAT(os.date_created, '%Y-%m')", binding_table="wc_order_stats", datatype="string",
    ),
]

# --------------------------------------------------------------------------
# JOIN_GRAPH
# --------------------------------------------------------------------------
JOIN_GRAPH = [
    JoinPath(source="wc_order_stats", target="wc_order_product_lookup",
             on_clause="os.order_id = opl.order_id"),
    JoinPath(source="wc_order_stats", target="wc_customer_lookup",
             on_clause="os.customer_id = cl.customer_id"),
    JoinPath(source="wc_order_stats", target="wc_order_coupon_lookup",
             on_clause="os.order_id = ocl.order_id"),
    JoinPath(source="wc_order_stats", target="wc_order_tax_lookup",
             on_clause="os.order_id = otl.order_id"),
    JoinPath(source="wc_order_product_lookup", target="posts",
             on_clause="opl.product_id = pp.ID"),
    JoinPath(source="wc_order_product_lookup", target="wc_product_meta_lookup",
             on_clause="opl.product_id = pml.product_id"),
    JoinPath(source="wc_order_product_lookup", target="term_relationships",
             on_clause="opl.product_id = tr.object_id"),
    JoinPath(source="term_relationships", target="term_taxonomy",
             on_clause="tr.term_taxonomy_id = tt.term_taxonomy_id AND tt.taxonomy = 'product_cat'"),
    JoinPath(source="term_taxonomy", target="terms",
             on_clause="tt.term_id = tm.term_id"),
    # Direct catalogue edge: a product's post row and its meta-lookup row share
    # the product id. Without this, a catalogue query joining product name to a
    # stock predicate would be bridged through the order-item fact and silently
    # restricted to products that have been ordered.
    JoinPath(source="posts", target="wc_product_meta_lookup",
             on_clause="pp.ID = pml.product_id"),
]

#: Product-side join variants for catalogue roots (see SQLCompiler.SMART_JOINS).
SMART_JOINS = {
    "posts": {
        "wc_product_meta_lookup": "LEFT JOIN `posts` pp ON pp.ID = pml.product_id",
    },
    "wc_product_meta_lookup": {
        "posts": "LEFT JOIN `wc_product_meta_lookup` pml ON pml.product_id = pp.ID",
    },
}

# --------------------------------------------------------------------------
# Predicates / approved fragments
# --------------------------------------------------------------------------
SYNONYMS: dict = {}
PREDICATE_FIELD = "__Approved_predicate__"

APPROVED_PREDICATES = {
    "low_stock": {
        # WooCommerce flags low stock when a stock-managed product's quantity
        # falls to or below the store's low-stock threshold
        # (woocommerce_notify_low_stock_amount, default 2). This fragment is a
        # fixed, key-referenced WHERE fragment — nothing in it is user-supplied.
        "sql": "pml.stock_quantity IS NOT NULL AND pml.stock_quantity <= 2 AND pml.stock_status <> 'outofstock'",
        "tables": ["wc_product_meta_lookup"],
        "label": "Low stock",
        "description": "Stock-managed products at or below the store low-stock threshold.",
        "source": "woocommerce_notify_low_stock_amount (default 2); WC_Admin Stock report",
    },
}

BUSINESS_LOGIC_MAPPINGS = {
    "low stock": {"predicate": "low_stock"},
    "low_stock": {"predicate": "low_stock"},
    "understocked": {"predicate": "low_stock"},
}

#: Matrix summaries are a nopCommerce-specific report shape; none ported here.
MATRIX_SUMMARIES: dict = {}

# --------------------------------------------------------------------------
# ALIAS_TO_TABLE — reverse lookup from SQL alias → table name.
# --------------------------------------------------------------------------
ALIAS_TO_TABLE = {
    "os": "wc_order_stats",
    "opl": "wc_order_product_lookup",
    "cl": "wc_customer_lookup",
    "pp": "posts",
    "pml": "wc_product_meta_lookup",
    "tr": "term_relationships",
    "tt": "term_taxonomy",
    "tm": "terms",
    "ocl": "wc_order_coupon_lookup",
    "otl": "wc_order_tax_lookup",
}

# ==========================================================================
# Compiler-owned constants (nopCommerce hard-codes these in compiler.py).
# Supplying them here is the "compiler change" the portability study records;
# a cleaner design would have the compiler read them from the active schema.
# ==========================================================================
TABLE_ALIASES = {
    "wc_order_stats": "os",
    "wc_order_product_lookup": "opl",
    "wc_customer_lookup": "cl",
    "posts": "pp",
    "wc_product_meta_lookup": "pml",
    "term_relationships": "tr",
    "term_taxonomy": "tt",
    "terms": "tm",
    "wc_order_coupon_lookup": "ocl",
    "wc_order_tax_lookup": "otl",
}

#: Deterministic join order: the order hub first, its direct facts next,
#: product and taxonomy last.
JOIN_ORDER = {
    "wc_order_stats": 0,
    "wc_customer_lookup": 10,
    "wc_order_product_lookup": 10,
    "wc_order_coupon_lookup": 10,
    "wc_order_tax_lookup": 10,
    "posts": 20,
    "wc_product_meta_lookup": 20,
    "term_relationships": 30,
    "term_taxonomy": 40,
    "terms": 50,
}

JOIN_CLAUSES = {
    "wc_order_product_lookup": "LEFT JOIN `wc_order_product_lookup` opl ON os.order_id = opl.order_id",
    "wc_customer_lookup": "LEFT JOIN `wc_customer_lookup` cl ON os.customer_id = cl.customer_id",
    "wc_order_coupon_lookup": "LEFT JOIN `wc_order_coupon_lookup` ocl ON os.order_id = ocl.order_id",
    "wc_order_tax_lookup": "LEFT JOIN `wc_order_tax_lookup` otl ON os.order_id = otl.order_id",
    "posts": "LEFT JOIN `posts` pp ON opl.product_id = pp.ID",
    "wc_product_meta_lookup": "LEFT JOIN `wc_product_meta_lookup` pml ON opl.product_id = pml.product_id",
    "term_relationships": "LEFT JOIN `term_relationships` tr ON opl.product_id = tr.object_id",
    "term_taxonomy": "LEFT JOIN `term_taxonomy` tt ON tr.term_taxonomy_id = tt.term_taxonomy_id AND tt.taxonomy = 'product_cat'",
    "terms": "LEFT JOIN `terms` tm ON tt.term_id = tm.term_id",
}
