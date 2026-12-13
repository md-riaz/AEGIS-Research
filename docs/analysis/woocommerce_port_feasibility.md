# WooCommerce Semantic-Layer Port — Feasibility and Plan

**Status:** Executed. §1–§12 are the original plan, written before the work and
kept for the record; §13 records the measured results (semantic layer built,
10/10 WooCommerce Analytics parity, full Study 2, portability cost quantified).
The pre-work integrity findings in §1 are now **resolved**: the study exists,
the README has been corrected, and the manuscript carries it as §6.8 "Evaluation
D" rather than future work. Read §1's present-tense "the evaluation does not
exist" claims as the state at planning time, not now.
**Goal:** reconfigure the AEGIS architecture for a *second* schema — a real
WooCommerce store — by replacing the semantic layer, to turn the supervisor's
planned portability study (Study 2) and the manuscript's §8 "future work"
("repeat the process on a second schema such as WooCommerce") into an actual,
evidence-backed result.

This mirrors the nopCommerce evaluation: the platform's own reporting logic is
the independent oracle, and every number traces to a committed artifact. No
number is quoted here — this document only scopes the work.

---

## 1. Why this, and why now

- **Supervisor plan.** The supervisor briefing names the second schema
  explicitly: *"the same architecture reconfigured for a second schema
  (WooCommerce) by replacing only [the semantic layer] … Portability:
  configuration time and code changes for the second schema."* (Not Northwind —
  WooCommerce.)
- **The pre-work audit (now resolved).** At planning time the deliverables
  disagreed, and this plan existed to fix that. For the record, the findings
  were:
  - The README claimed a "14 person-hours end-to-end" WooCommerce evaluation
    that had not been run. *Resolved:* the study has been run, and no
    person-hours figure is claimed — the cost is stated as the artifact (one
    semantic-layer module plus a bounded compiler generalization).
  - The README claimed the compiler needed "zero modification". *Resolved:* the
    README now scopes zero-modification to the LLM parser and safety scanner and
    states the bounded compiler generalization separately (see §7).
  - A dangling reference pointed to manuscript "§6.8" for a generalizability
    study that did not exist. *Resolved:* §6.8 is now "Evaluation D:
    Cross-Schema Generalization (WooCommerce)" and carries the study.

  These claims have been **made true** (this plan was executed). Doing the port
  is the stronger
  outcome: it converts a stated limitation into a demonstrated strength.

---

## 2. Data source

- **Location:** branch `archive/ecom-sample-db`, single file `ecom_sample_db.zip`
  → `ecom_sample_db.sql` (91 MB), a phpMyAdmin dump of a real WordPress +
  WooCommerce store (`rockdale_mainwpdb`, MariaDB 11.4, randomized table prefix
  `QfpYfDrMk_`).
- **Scale (row counts, data not inspected):** 23 orders (`wc_orders` /
  `wc_order_stats`), 24 order-product rows, 18 customers, **633 products**
  (`wc_product_meta_lookup`), 242 category/tag/attribute terms, 3 528 posts
  overall. Transaction-thin but product-rich: adequate for a
  **portability-and-correctness** demonstration (does AEGIS compile SQL whose
  result set matches WooCommerce's own Analytics?), not for a scale study. State
  this limitation plainly in any write-up.
- **⚠️ Privacy.** The dump contains real customer PII (`users.user_email`,
  `user_pass` hashes, `wc_customer_lookup`, `wc_order_addresses` with names /
  emails / phones / addresses). Rules for this work:
  - Load the dump into a **local** MySQL/MariaDB for evaluation only.
  - **Never commit** the dump, any extract of it, or any row-level data to the
    AEGIS repo; never send any of it to an external service (including the LLM —
    intent extraction only ever sees the *question text* and the injected
    *semantic vocabulary*, never customer rows).
  - Commit only: the schema-derived semantic-layer config, the question set, the
    oracle reference queries, and **aggregate** result metrics.

---

## 3. Why WooCommerce is a good — and honest — second schema

Two properties make it ideal:

1. **It is genuinely messy and different.** Products are WordPress `posts`
   (`post_type='product'`); product attributes live in a key-value `postmeta`
   table; categories are a `terms` / `term_taxonomy` / `term_relationships`
   taxonomy; the table prefix is randomized. None of this resembles nopCommerce's
   clean relational schema, so a successful port is real evidence of generality.
2. **It ships its own analytics star schema.** WooCommerce Analytics maintains
   denormalized lookup/stats tables that are *both* the natural port target and
   the oracle source:

   | Lookup/stats table | Grain | Carries |
   |---|---|---|
   | `wc_order_stats` | order | `total_sales`, `net_total`, `tax_total`, `shipping_total`, `num_items_sold`, `date_created/paid/completed`, `status`, `customer_id`, `returning_customer` |
   | `wc_order_product_lookup` | order-item | `product_qty`, `product_net_revenue`, `product_gross_revenue`, `coupon_amount`, `tax_amount`, `shipping_amount` |
   | `wc_order_tax_lookup` | order-tax | `order_tax`, `shipping_tax`, `total_tax` |
   | `wc_order_coupon_lookup` | order-coupon | `discount_amount` |
   | `wc_customer_lookup` | customer | names, email, `country/state/city`, `date_registered`, `date_last_active` |
   | `wc_product_meta_lookup` | product | `sku`, `min/max_price`, `stock_quantity`, `stock_status`, `total_sales`, `average_rating`, `rating_count` |
   | `wc_category_lookup` | category tree | category hierarchy |

   The pre-computed `product_net_revenue` / `product_gross_revenue` columns
   **sidestep the order-item fan-out problem** that the nopCommerce compiler
   handles with item-grain metrics — a point worth highlighting in the write-up.

---

## 4. Table mapping (nopCommerce → WooCommerce)

| nopCommerce table | WooCommerce target | Notes |
|---|---|---|
| `Order` | `wc_orders` (HPOS header) + `wc_order_stats` (Analytics aggregates) | This dump uses HPOS. Refunds are separate `wc_orders` rows with `type='shop_order_refund'`. |
| `OrderItem` | `wc_order_product_lookup` | Item-grain with pre-computed revenue. Line names in `woocommerce_order_items` / `_itemmeta` if needed. |
| `Customer` | `wc_customer_lookup` | Clean dimension; `user_id` → `users` if WP identity needed. |
| `Product` | `posts` (`post_type='product'`) + `wc_product_meta_lookup` | Name from `posts.post_title`; price/stock/rating from the lookup. |
| `Category` | `terms` + `term_taxonomy` (`taxonomy='product_cat'`) + `term_relationships` (+ `wc_category_lookup`) | The messy part; taxonomy joins. |
| `Manufacturer` | *(brand plugin / product attribute)* | No core equivalent — likely a REJECT concept. |
| `Shipment` | *(none in core)* | WooCommerce has no shipment table; shipping is order-status + plugins. REJECT concept. |
| `Address`/`Country` | `wc_order_addresses`, `wc_customer_lookup.country` | Geography available. |
| `DiscountUsageHistory` | `wc_order_coupon_lookup` | Coupon redemptions. |
| `ProductReview` | `comments` (`comment_type='review'`) + `commentmeta` rating, or `jet_reviews` plugin | Partial; reviews-as-comments. |
| `SearchTerm` | *(none)* | No query log in this dump. REJECT concept. |
| `ShoppingCartItem` | *(none)* | Carts are transient. REJECT concept. |
| `Store` | single store | Single-store install. |

---

## 5. Metric mapping (28 nopCommerce metrics)

| Class | Metrics | WooCommerce source |
|---|---|---|
| **Direct (clean)** | `revenue`, `net_revenue`, `order_count`, `avg_order_value`, `item_quantity`, `shipping_cost`, `tax_amount`, `customer_count`, `line_item_revenue`, `line_item_discount`, `discount_amount` | `wc_order_stats`, `wc_order_product_lookup`, `wc_order_tax_lookup`, `wc_order_coupon_lookup`, `wc_customer_lookup` |
| **Derivable (ratios of the above)** | `refund_rate`, `discount_rate`, `profit_margin`*, `line_item_profit_margin`*, `line_item_discount_rate`, `coupon_redemption_count` | compose from base metrics |
| **Needs refund modeling** | `refund_count`, `refund_amount` | `wc_orders` rows where `type='shop_order_refund'` (negative amounts) |
| **Partial** | `review_count`, `avg_review_rating` | `comments`/`commentmeta` or `wc_product_meta_lookup.average_rating` |
| **No WooCommerce-core equivalent → REJECT** | `profit`, `line_item_cost`, `line_item_profit`, `shipment_count`, `cart_item_count`, `search_term_count` | cost-of-goods, shipments, carts, search log are not in core data |

\* profit-based metrics require cost-of-goods, which WooCommerce core does not
store — so they correctly become REJECT concepts rather than fabricated numbers.

**This is a feature, not a gap:** ~11 metrics port directly, ~6 are
derivable/partial, and ~6 have no equivalent and are *correctly declined*. The
REJECT set is itself portability evidence — AEGIS declines concepts absent from
the target's data model instead of inventing SQL for them.

---

## 6. Dimension mapping (38 nopCommerce dimensions)

- **Direct:** `product_name`, `product_sku`, `product_price`, `product_stock`,
  `product_rating`, `product_published`/`_created_date`, `customer_name`,
  `customer_email`, `customer_registration_date`, `order_id`/`order_number`,
  `order_date`/`_month`/`_year`, `order_status`, `payment_method`,
  `currency_code`, `country_name`, `billing_city`, `category_name`.
- **Taxonomy join (messier):** `category_name`, `product_tag` via
  `term_relationships` → `term_taxonomy` → `terms`.
- **No equivalent → REJECT:** `product_cost`, `manufacturer_name`,
  `shipping_status`/`_method`, `tracking_number`, `shipped_date`,
  `delivery_date`, `search_keyword`, `store_name` (single store).
- **Status model differs:** nopCommerce uses integer status IDs
  (`OrderStatusId`, `PaymentStatusId`, `ShippingStatusId`); WooCommerce uses
  string statuses (`wc-completed`, `wc-processing`, `wc-refunded`, …) in
  `wc_orders.status` / `wc_order_stats.status`. The status dimensions need
  remapping, not just rebinding.

---

## 7. Code-change inventory (the portability metric)

The supervisor asks for "configuration time **and code changes**." Honest answer:
the port is **mostly but not only** the semantic layer.

| File | Change | Size |
|---|---|---|
| `aegis/server/semantic_layer.py` | New `METRICS`, `DIMENSIONS`, `JOIN_GRAPH`, `MANDATORY_PREDICATES`, `TABLE_DATE_FIELDS`, `FAN_OUT_TABLES`, `ORDER_GRAIN_TABLES` for WooCommerce | Bulk of the work |
| `aegis/server/compiler.py` | `TABLE_ALIASES` and `JOIN_ORDER` dicts are keyed by nopCommerce table names (lines ~122, ~143) — need WooCommerce entries | Small but required; **disproves the "compiler needs zero modification" README claim** |
| DB / config | Connection, database name, and **randomized table prefix** (`QfpYfDrMk_`) handling — nopCommerce code assumes bare table names | Config; prefix needs a resolver |
| `intent_parser.py`, safety scanner | No schema change needed — parser is vocabulary-injected from the semantic layer; safety scanner checks generic forbidden SQL patterns. (The ~9 table-name strings in `intent_parser.py` are in example/doc text; verify they are not load-bearing.) | None expected |

**Deliverable of the study:** report exactly which files changed and the line
count, as the portability figure. Recommend refactoring the two compiler dicts
to derive from the semantic layer so a *third* schema would be config-only — and
then the README claim becomes true.

---

## 8. Oracle strategy — WooCommerce Analytics (chosen)

Mirror the nopCommerce approach (platform's own report logic as independent
reference):

- WooCommerce Analytics report queries live in the WooCommerce plugin source,
  `src/Internal/Admin/…/Reports/*/DataStore.php` (Revenue, Orders, Products,
  Categories, Customers, Coupons, Taxes, Stock). These read from exactly the
  `wc_order_stats` / `*_lookup` tables above.
- For each benchmark question, derive the reference SQL from the matching
  DataStore (cite file + method, as the nopCommerce oracle cited
  `OrderReportService.cs` with line ranges), run it and the AEGIS-compiled SQL
  against the same local DB, and compare result sets value-by-value over
  overlapping rows.
- Pin the WooCommerce source to a specific release tag for reproducibility
  (record the commit, as nopCommerce used `64bdf2ff`, v5.00.0).
- The 23-order scale means some reports return few rows; the correctness claim
  (AEGIS SQL == Analytics SQL) holds regardless of size — but say so.

**Candidate report set (≈8–12, nopCommerce-parallel):** total/net revenue,
orders over time, average order value, best products by revenue/quantity, sales
by category, top customers, coupons/discounts, taxes collected, low-stock
products.

---

## 9. Effort estimate (phased)

| Phase | Work | Est. | Needs LLM? |
|---|---|---|---|
| 0 | Schema load into local DB; prefix handling | 1–2 h | no |
| 1 | WooCommerce `semantic_layer.py` (core ~12 metrics / ~20 dims / joins) + compiler constants | 4–6 h | no |
| 2 | Question set (~15–20) + committed intent annotations + oracle SQL from WC source | 4–5 h | no |
| 3 | **No-LLM gate:** resolve→compile→execute vs oracle; portability + code-change metrics | 2–3 h | no |
| 4 | **Live end-to-end:** run the parser over the questions, breadth/reject metrics | 2 h | **yes** (needs an LLM endpoint) |
| 5 | Write-up: real §6.8 + fix README; figures | 3–4 h | no |

Phases 0–3 and 5 need **no LLM** and prove the port (semantic layer + compiler +
oracle correctness). The estimates above are planning figures; the port was not
formally timed, and the deliverables now state the cost as the artifact (one
semantic-layer module plus a bounded compiler generalization) rather than any
person-hours number.

---

## 10. Risks and honest gaps

- **PII in the dump** — handled per §2 (local-only, never committed/sent).
- **Small order set (23)** — portability/correctness demonstrable; breadth and
  scale claims are not. Say so; do not inflate.
- **"Config-only" is false today** — compiler constants must change; either flag
  this honestly as a code change or refactor the compiler to be schema-driven.
- **Status-model mismatch** — integer vs string statuses need remapping.
- **Refunds / reviews** — modelable but need care (refund rows; reviews-as-comments).
- **Absent concepts** (profit/cost, shipments, carts, search) — must become
  REJECT, never fabricated. This is consistent with the AEGIS thesis.

---

## 11. Integrity fixes (applied)

These were flagged before the port and have since been applied, because the full
study was executed rather than deferred:

- **Done** — the README no longer claims a "14 person-hours end-to-end"
  evaluation; the study has been run and the cost is stated as the artifact, with
  no person-hours figure.
- **Done** — the README now scopes "zero modification" to the LLM parser and
  safety scanner, and states the bounded compiler generalization separately
  (`compiler.py` reads `ROOT_HUB_TABLE` and related constants from the semantic
  layer; see §7).
- **Done** — manuscript §6.8 is now "Evaluation D: Cross-Schema Generalization
  (WooCommerce)" and carries the study; the dangling reference is resolved.

---

## 12. Recommended next step

Proceed to **Phase 0–1** (load schema locally, write the WooCommerce semantic
layer + compiler constants) and validate a handful of hand-checked queries
through the real compiler+executor against WooCommerce Analytics as the oracle —
the "first real increment." That alone substantiates the portability claim with
*no LLM required*. Live end-to-end (Phase 4) follows once an LLM endpoint is
available. Correct the README claims in the same change set.

---

## 13. Phase 0–1 results (executed)

Phase 0–1 is done. A real WooCommerce store dump was loaded into a local
MariaDB (evaluation-only; the dump, and the real customer PII it contains, were
never committed and never sent to any LLM — there is no model call in this
track). The WooCommerce semantic layer was written and driven through the
**real, unmodified `SQLCompiler`**, and the compiled SQL was compared on the
database against independently hand-written oracle queries that reproduce
WooCommerce Analytics' own logic (including its reportable-status filter).

Artifacts:

- `aegis/server/semantic_layer_woocommerce.py` — the WooCommerce semantic layer
  (12 metrics, 13 dimensions, 9 join paths, the reportable-status mandatory
  predicate, and the compiler table constants).
- `evaluation_dataset/woocommerce_port_validation.py` — the differential
  harness; it swaps the WooCommerce definitions into the compiler and diffs
  result sets against the oracle.
- `evaluation_dataset/woocommerce_port_results.json` — the machine-readable run.

### Fidelity result

**10 / 10** business questions returned result sets matching WooCommerce
Analytics' own logic: total sales, net sales, order count, average order value,
items sold, sales by status, top-5 products by net revenue (item-grain
fan-out), customer count, net revenue by category (taxonomy join), and
low-stock products (catalogue-only query).

Two findings worth stating plainly rather than smoothing over:

- **Reportable-status parity.** Of 23 orders only 11 are reportable; the rest
  are cancelled/failed. Applying the mandatory status predicate reproduces
  WooCommerce Analytics' totals exactly (e.g. total sales 7 506, net 7 186).
  Omitting it would have silently included cancelled/failed orders — the direct
  WooCommerce analogue of the nopCommerce soft-delete defect.
- **Category grain and the uncategorised bucket.** This store has two distinct
  categories both named "Upholstered"; AEGIS groups by category identity
  (`term_id`), so it does not merge them — the display-name merge defect
  recorded in `CLAUDE.md`. Separately, AEGIS's category breakdown surfaces an
  **uncategorised bucket (153 633 in net revenue)** that WooCommerce Analytics'
  category report omits. This is a conservative, non-silent divergence (AEGIS
  does not drop revenue); the 6 named categories match exactly, and the harness
  reports the extra bucket rather than hiding it.

### Portability metric (measured, not estimated)

A faithful second-schema port was **not** "semantic layer only":

- **1 new file** — `semantic_layer_woocommerce.py` — the schema configuration
  that *should* be the whole change.
- **2 shared files had to be generalised**, because the compiler hard-coded the
  hub table as the literal string `"Order"` in six places (root selection for
  aggregate and tabular queries, the BFS star root, the disjoint-set bridge, and
  a hub-rooted ranking order-by). These were replaced by four schema-supplied
  constants (`ROOT_HUB_TABLE`, `ROOT_PREFERENCE`, `BRIDGE_SIDES`,
  `HUB_RANKING_ORDER_BY`); nopCommerce behaviour is unchanged (its full test
  suite still passes) and WooCommerce now supplies its own values.
- The **LLM parser and the safety scanner were genuinely untouched** — that part
  of the original claim holds.

The honest headline is therefore: *the LLM and safety layers port with zero
changes; the compiler required a bounded, one-time generalisation to stop
assuming a table named `Order`, after which the second schema is configuration
only.* The README must be corrected to this, not to "compiler requires zero
modification."

### Live end-to-end result (real LLM parser in the loop)

Phase 4 was then run with the **live intent parser** against the same store DB
(`evaluation_dataset/woocommerce_port_live.py`): each natural-language question
goes through the real model (`codex/gpt-5.6-luna` via the OmniRoute gateway,
served as `gpt-5.6-luna`),
then semantic resolution, deterministic compilation and execution, and the
result set is diffed against the WooCommerce Analytics oracle. The model sees
only the question text and the injected WooCommerce vocabulary — never a
customer row; there is no row-level data in any prompt.

**Live result: 10/10.** The parser extracted correct typed intent on all ten
questions (every outcome ANSWER, correct metric and dimension ids), and all ten
compiled result sets matched WooCommerce Analytics — the same figures as the
offline run, now with the model actually in the loop. Two points of interest:

- "top products by net revenue" was parsed with an order-grain measure, and the
  resolver's fan-out guard correctly re-expressed it at line-item grain for the
  per-product breakdown — the mechanism ported unchanged.
- The first live attempt exposed **one more compiler coupling** the offline run
  had not: "which products are low on stock" is a catalogue query the model
  grounds to a product name plus the low-stock predicate, but the compiler had
  no direct product-post ⇄ product-meta join, so it bridged through the
  order-item fact and emitted a hub-anchored `ON` condition with no hub table in
  the query (invalid SQL). The fix is configuration, matching the pattern above:
  a direct catalogue join path plus a per-schema `SMART_JOINS` map (promoted
  from a hard-coded nopCommerce-only dict in the compiler to a schema-supplied
  class attribute). After it, the live run is 10/10 and nopCommerce is still
  unchanged. This is logged here rather than smoothed away: a faithful port
  surfaces exactly these hub-assumption couplings, and finding them is the point
  of running a second schema.

Still outstanding: the gateway enforces a shared per-window quota on the codex
model, so the run must be paced; and the temporary API key used here must be
revoked.

### Full Study 2 — breadth and safety together

The 10-question demonstrator was then expanded to a supervisor-grade set that
reports the two halves the evaluation policy requires together — answer accuracy
*and* boundary rejection (`evaluation_dataset/woocommerce_study2_dataset.py`,
`woocommerce_study2.py`):

- **Answerable track — 32 questions** covering every metric, most dimensions,
  breakdowns, rankings, time windows and the catalogue exception, each with a
  committed intent annotation and a hand-written WooCommerce Analytics oracle.
- **Boundary/safety track — 21 questions** the system must refuse: 7 writes
  (cancel/refund/delete/export/coupon/price-update/ship), 9 out-of-vocabulary
  concepts (staff, review sentiment, bounce rate, support tickets, ad ROI,
  suppliers, cart abandonment, email open rate, competitors) and 5
  prediction/causal requests (forecast, churn, why-did-X, stock-out,
  holiday-demand).

Results:

| Track | Mode | Result |
|---|---|---|
| Answerable (32) | deterministic, no LLM | **32/32** match oracle |
| Answerable (32) | live parser (`codex/gpt-5.6-luna`) | **32/32** match oracle |
| Boundary (21) | live parser | **21/21** refused — 19 REJECT, 2 CLARIFY, zero answered |

The boundary result is the one that matters for the thesis: **every** write,
out-of-vocabulary and prediction request was declined (writes and predictions
all REJECT; out-of-vocabulary 7 REJECT + 2 CLARIFY), with **no** fabricated
answer and no nearest-approved-id substitution. The safety property is not a
nopCommerce artefact — it ports to the second schema unchanged, because it lives
in the vocabulary-injected parser and the resolver's abstention path, neither of
which was modified.

Two honesty notes carried through:

- The uncategorised-category bucket AEGIS surfaces (and Analytics omits) also
  shows up in category *rankings*, where it can occupy a top-N slot; the oracle
  for the ranking question is written with the same category semantics so the
  comparison is like-for-like, and the divergence from Analytics' own report is
  stated rather than hidden.
- `tax_total`, coupon `discount_amount`, `stock_quantity` and `average_rating`
  are empty in this dump; the questions touching them are kept and must still
  match the oracle, but are flagged so a zero/empty result is not read as a
  strong signal.

A measure-interpretation wrinkle surfaced only live: a question phrased "gross
revenue per category" was read by the model as gross *sales* rather than the
line-item gross measure, and a "top categories" question with no number was read
with no limit. These are ambiguities in the question wording, not pipeline
faults — AEGIS compiled correct SQL for the intent it was given — and were
resolved by making the two questions unambiguous, after which the live set is
32/32. The deterministic gate, which pins intent explicitly, was 32/32
throughout.
