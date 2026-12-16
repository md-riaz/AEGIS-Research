# AEGIS Evaluation Evidence Release — 2026-12-11

**Release identifier:** `evaluation-2026-12-11`  
**Evaluation snapshot commit:** `362831160cf1b266f0f45a25b299d5263bceddae`  
**Frozen release commit:** created with this manifest  
**Evaluation date:** 11 December 2026 (UTC)  
**Scope:** the fixed 500-question nopCommerce natural-language benchmark and the 20 nopCommerce report prompts, together with the captured live LLM intents, generated AEGIS SQL, and report-comparison artifacts.

## Purpose

This manifest creates a date-stamped, Git-addressable evidence boundary for the
submitted evaluation materials. It freezes the exact files used to substantiate
claims while the thesis/manuscript is revised. A later code or documentation
change does not change the contents of this evidence release.

This is an **evidence release**, not a claim that the results have been rerun
against every commit after 11 December 2026. The results must be rerun before
being presented as measurements of later implementation revisions.

## What is frozen

| Evidence | Frozen file | What it contains |
|---|---|---|
| 500 questions | `nopcommerce_500_natural_questions.json` | 500 prompts, expected outcomes, and committed/gold intent annotations: 425 supported and 75 boundary requests. |
| 500-question live run | `nopcommerce_500_live_benchmark_results.json` | Per prompt: actual LLM `parsed_intent`, resolved model, expected intent, decision, generated SQL where answered, database execution status, and timings. |
| 500-question deterministic gate | `nopcommerce_500_dataset_results.json` | Mapper/compiler/database verification from committed annotations; no LLM call. |
| 20 report prompts and AEGIS SQL | `report_suite_results.json` | The fixed report prompts, outcomes, compiled SQL, parameters, and explanations. |
| 20-report data differential | `report_differential_results.json` | Same-database comparisons between AEGIS SQL and nopCommerce oracle SQL. |
| Platform report semantics | `nopcommerce_report_semantics.json` | Source-derived semantics and citations for the report set. |
| Platform report oracle SQL | `nopcommerce_report_oracles.json` | Reference SQL used by the result-set differential. |

## Recorded results (historical snapshot)

These figures describe the frozen 11 December 2026 run artifacts only.

### Live 500-question run

- Parser success: **500/500**.
- Core-slot intent match on supported requests: **386/425**.
- Supported requests answered and executed: **421/425**.
- Boundary requests not answered: **75/75** — 64 rejected and 11 clarified.
- Silent substitution: **0/500**.

`Supported execution validity` means the compiled SQL executed without a
database error. It does **not** establish that every returned value is the
intended business answer.

### Twenty-report track

- Report shape/SQL emission: **19/20**.
- Same-database exact differential matches: **15/20**.
- Low Stock was not compiled in this run because the parser placed
  `product_stock` in the metric slot and the resolver rejected it.

The report-suite result is a reachability/compilation gate. The differential is
the result-set comparison, but both figures are limited to the specified report
prompts, oracle definitions, and seeded database.

## Interpretation boundary

1. The LLM returned the recorded typed intent objects; it did not author SQL.
   AEGIS derived SQL deterministically after semantic resolution.
2. The 500-question dataset is fixed but author-generated. Its boundary labels
   are not an estimate of real-world request distribution.
3. The report differential is stronger than execution-only evidence, but is not
   a general semantic-accuracy measure. It covers 20 report-shaped requests on
   one seeded database.
4. Do not treat the duplicated `*_luna.json` files as independent evaluation
   runs; they duplicate the canonical results included here.
5. The direct LLM-to-SQL baseline is intentionally excluded from this release.
   Its stored model identifier differs in format from the AEGIS live-run rows,
   so it should be frozen in a separate paired-baseline release only after
   exact model/version/configuration provenance is confirmed.

## File integrity

SHA-256 values below identify the exact evidence files in this release.

| File | SHA-256 |
|---|---|
| `evaluation_dataset/nopcommerce_500_natural_questions.json` | `1B1DB346E6C2E20F998975A430F8A57E702AE7CE35F884A8531DD43A01C157EA` |
| `evaluation_dataset/nopcommerce_500_live_benchmark_results.json` | `562199513F5E9E82428E144AF1CBCA84606AC454D1ECE78DD6B5BE4387BE29C7` |
| `evaluation_dataset/nopcommerce_500_dataset_results.json` | `24FDF1D2390480829AD6256274A32587F2D286AA9B19CE4B334CADA56CE1F4CB` |
| `evaluation_dataset/report_suite_results.json` | `D70CD825067F79CA6CCC454CB6E9CBD64628F71271A231959CBB76926352E37D` |
| `evaluation_dataset/report_differential_results.json` | `5F32BA465FFA7206BAD3EF1B55F157C732A107AB1801D28D00158FD97D597CD8` |
| `evaluation_dataset/nopcommerce_report_semantics.json` | `96F5879A76516929FE495B0B3B1CA0C2C2EF451DE67D591A2585D3AF704CB6AD` |
| `evaluation_dataset/nopcommerce_report_oracles.json` | `26171D23B9F3AF9FD62707978C3ACD3C7AFC9BA3F0E83FCEA1E428B331DA78EE` |

## Reproduction order

For a fresh evidence release after implementation changes:

```bash
python evaluation_dataset/verify_nopcommerce_500_dataset.py
python evaluation_dataset/verify_report_suite.py
python evaluation_dataset/verify_report_differential.py
python evaluation_dataset/run_nopcommerce_500_live_benchmark.py
```

Run the report suite before the differential because the differential consumes
the suite output. Store a new dated manifest and annotated Git tag; never
silently replace this release.
