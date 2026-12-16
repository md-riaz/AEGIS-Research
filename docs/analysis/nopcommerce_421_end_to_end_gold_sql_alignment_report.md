# End-to-End Gold SQL Semantic Alignment Evaluation

## Purpose

This report evaluates the SQL that AEGIS actually emitted in the recorded live
500-question run. It addresses a different question from the deterministic
mapper/compiler gate:

> When the live LLM pipeline reaches SQL generation for a supported prompt, does
> the emitted SQL preserve the target business semantics in a separately
> authored gold SQL reference?

The assessed population is **421**, not 425. Four of the 425 corpus-supported
prompts did not reach SQL generation in the recorded live run, so they have no
end-to-end generated SQL to align.

## Result

| Measure | Result |
|---|---:|
| Corpus-supported prompts | 425 |
| Live prompts reaching SQL generation and execution | 421 |
| Gold SQL semantically aligned | **391/421 (92.9%)** |
| Gold SQL semantic mismatch | 30/421 (7.1%) |
| Supported prompts with no generated SQL | 4/425 |

This is a static SQL semantic-alignment result. It is **not** database result-set
verification, returned-value accuracy, external validation, a held-out study,
or independent human annotation.

## Method

- The target intent comes from the committed 425 supported corpus labels.
- `evaluation_dataset/gold_sql_nopcommerce.py` separately renders gold SQL from
  a reference definition of the relevant business metric, table grain, joins,
  soft-delete filters, temporal window, grouping, ranking, and listing filter.
  It does not import or call the AEGIS compiler, mapper, semantic layer, or time
  grammar.
- `evaluation_dataset/review_nopcommerce_421_gold_sql_alignment.py` reviews the
  SQL saved in the live run using explicit static semantic requirements. Each
  output row preserves the prompt, target intent, LLM parsed intent, gold SQL,
  AEGIS SQL, status, and explanation.
- Exact SQL string equality is not required. A query passes where it expresses
  the same target business semantics. Seven parser-slot differences were
  individually accepted because the emitted SQL still preserved the requested
  meaning (monthly bucket emitted as `order_month`, or Pending emitted as
  `OrderStatusId = 10`).

## Error analysis

The 30 mismatches are transparent rather than folded into execution validity:

| Category | Count | IDs / pattern |
|---|---:|---|
| Requested ranking limit omitted | 20 | NQ256–NQ294 even IDs; the emitted query returned top 100 rather than top 10. |
| Wrong result shape or temporal grain | 2 | NQ160 listed order rows instead of country counts; NQ295 used daily rather than monthly revenue buckets. |
| Wrong monthly registration grain | 1 | NQ309 used day rather than month buckets. |
| Wrong customer display identity | 2 | NQ311–NQ312 emitted customer names rather than requested emails; NQ312 also omitted the top-10 limit. |
| Requested top-10 limit omitted | 2 | NQ314 and NQ316. |
| Wrong refund predicate | 1 | NQ320 filtered payment status rather than `RefundedAmount > 0`. |
| Wrong listing projection | 1 | NQ323 emitted order ID rather than order number. |
| Requested top-5 limit omitted | 1 | NQ324 returned top 100 search terms. |

The four supported prompts that produced no SQL are NQ191, NQ317, NQ318, and
NQ361: two refund requests were clarified as ambiguous and two inventory
requests placed stock in the LLM metric slot and were rejected.

## Interpretation and limitation

The result is meaningful evidence for the thesis's first technical goal:
constrained natural language to SQL generation. It is stronger than reporting
only that SQL executes, because it exposes incorrect output shape, metric
interpretation, time grain, predicate, identity projection, and ranking limits.

Its limitations are material:

1. The target corpus labels and gold SQL were author-led. This is
   compiler-independent review, **not external independence**.
2. Static semantic review cannot prove both SQL statements return identical rows
   on every database state. A same-snapshot result-set differential remains a
   stronger follow-up.
3. The 421 generated rows include paraphrases that share a target SQL shape.
   All rows are reported because each was a live LLM parsing opportunity, but
   92.9% is not a unique-query-template coverage rate.
4. The corpus is author-generated. The measure does not estimate performance on
   held-out questions written by independent users.
5. The 11 December 2026 live run is a dated evidence artifact. A compiler or
   parser change requires regenerating the gold references/alignment output and
   freezing a new release.

## Thesis/slide wording

Use:

> **End-to-end Gold SQL semantic alignment: 391/421 (92.9%).** For the 421
> supported prompts that reached SQL generation in the dated live run,
> separately implemented reference SQL was used to assess metric, grain, joins,
> filters, time window, grouping, projection, ordering, and limit.

Immediately state:

> This is an author-led static SQL semantic-alignment audit; it is not
> result-set verification or external human validation.

Do not call this returned-value accuracy, database answer correctness, or
independent external validation.
