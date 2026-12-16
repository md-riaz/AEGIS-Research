# nopCommerce 425-Supported-Question Gold-Result Protocol

## Status and claim boundary

This protocol defines an **author-led, compiler-independent differential audit**
for every one of the 425 questions marked `expected_outcome: "answer"` in
`evaluation_dataset/nopcommerce_500_natural_questions.json`.

It is not external human validation, a held-out study, or an independently
annotated corpus. The question corpus and the oracle specification remain
researcher-authored. The audit is nevertheless stronger than execution validity:
it compares values returned by AEGIS SQL with values returned by separately
implemented reference SQL against the same immutable database snapshot.

The permitted claim after a successful run is:

> On the frozen nopCommerce fixture, AEGIS result sets matched separately
> authored reference-query result sets for N of 425 supported benchmark prompts.

The audit must not be called `external validation`, `independent annotation`, or
general real-world answer accuracy.

## Inputs and separation from AEGIS

The audit consists of these components:

1. The fixed 500-question corpus supplies only question IDs and the committed
   expected structured intent that defines the test target.
2. `evaluation_dataset/gold_oracle_nopcommerce.py` is a standalone renderer of
   reference SQL. It must not import `SQLCompiler`, `SemanticMapper`,
   `METRICS`, `DIMENSIONS`, `JOIN_GRAPH`, or AEGIS time-normalisation code.
3. Its own metric, dimension, relationship, filter, time-window, ordering, and
   identity declarations are a separately maintained transcription of the
   nopCommerce schema and source behavior.
4. `verify_nopcommerce_425_gold_differential.py` executes both SQL variants on
   one MySQL snapshot and compares canonical typed result rows.

The two query implementations may agree because they express the same intended
business definition, but no AEGIS compiler code or compiler-facing semantic
expression is used to render an oracle.

## Scope

The complete supported denominator is 425 questions. It includes scalar KPIs,
grouped aggregates, rankings, trends, and seven listings/filter cases. The
corpus has paraphrases that share the same expected intent; each question still
remains an audit row. The results artifact records a canonical signature so
readers can see repeated shapes rather than mistaking paraphrases for new query
semantics.

The 75 boundary questions are not part of this value audit; they remain covered
by the separate refusal/clarification evaluation.

## Database snapshot and clock

A valid run must record:

- source-code commit;
- SHA-256 of the question corpus;
- SHA-256 of this protocol and of the oracle renderer;
- MySQL server version and database name;
- schema/data snapshot identifier or hashes of the seed SQL files;
- UTC `as_of` timestamp;
- server session time zone.

The runner pins MySQL's session timestamp to `as_of`, so AEGIS SQL that contains
`UTC_TIMESTAMP()` and reference SQL use the same temporal boundary. Date ranges
are half-open: `[start, end)`.

## Result comparison

- Scalars compare one typed numeric/string value.
- Grouped and ranked rows compare all projected values in order, with a stable
  key where the displayed label is not an identity (notably customer records).
- Numeric values use `Decimal` and a declared tolerance.
- Rankings include a deterministic identity tie-breaker in the oracle; an
  otherwise equal order with ambiguous ties is reported explicitly rather than
  silently counted as a pass.
- Listings compare the selected identity and displayed columns, not only a row
  count.
- Each result records AEGIS SQL, reference SQL, parameters, row counts,
  previews, and the first mismatch reason.

## Adversarial fixture requirements

Before treating an all-425 result as final, the seed fixture should exercise:
soft-deleted orders/products/customers, duplicate customer names, multi-line
orders, quantities above one, category/manufacturer many-to-many mappings, zero
denominators, tied ranks, empty time windows, date boundaries, multiple customer
roles, and multi-warehouse stock.

## Reporting

Report the all-425 value-match numerator and denominator beside—not instead
of—parser fidelity, execution validity, and boundary non-answer behavior. A
matching result does not prove that a live parser selected the intended query;
the end-to-end live result separately measures that stage.
