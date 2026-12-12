# AEGIS evaluation — how the benchmark is built and why it is sound

This document is for a reviewer who wants to understand, without reading every
script, **what is measured, how, and why the method is defensible**. AEGIS'
claim is narrow: the language model extracts a *typed intent* only, and a
rule-based layer turns that intent into read-only SQL. The evaluation is
designed to test that claim, not to flatter it.

## 1. Two evidence tracks

They answer different questions and must not be conflated.

| Track | Question | Script | Output |
|---|---|---|---|
| **Breadth** — 500 natural-language questions | Over a fixed question set, what share does the pipeline answer, refuse, or ask to clarify — and is any absent value silently substituted? | `run_nopcommerce_500_live_benchmark.py` | `nopcommerce_500_live_benchmark_results.json` |
| **Fidelity** — nopCommerce's own 20 admin reports | Does the SQL AEGIS compiles return the *same data* as the platform's own report code? | `verify_report_suite.py` → `verify_report_differential.py` | `report_suite_results.json`, `report_differential_results.json` |

The question set and the report list are **not chosen by this project**: the
500 questions target a fixed nopCommerce semantic layer, and the 20 reports are
nopCommerce's own admin menu, compared against nopCommerce's own report code
read from source. There was no opportunity to pick questions the system was
known to handle.

## 2. Three ways the breadth track can be run — and what each proves

The model call (question → typed intent) is the only non-deterministic,
cost-bearing step. Everything after it — resolution, the ANSWER / CLARIFY /
REJECT decision, SQL compilation — is deterministic. That fact shapes three
distinct run modes:

1. **No-LLM regression gate** — `verify_nopcommerce_500_dataset.py`
   Feeds **committed intent annotations** straight into the mapper, no model.
   It guards the mapper and compiler against regressions. **It is not an
   end-to-end result and is never reported as though the model were in the
   loop.**

2. **Live end-to-end** — `run_nopcommerce_500_live_benchmark.py`
   Runs the full pipeline with the live parser against whatever model
   `LLM_MODEL` names on an OpenAI-compatible `LLM_BASE_URL`; the reported run
   used `gpt-5.6-luna`. This is the real breadth result: the model is in
   the loop. Each row stores the **full parsed intent** (`model_dump`), the
   resolved model id, the decision, the credible unmapped concepts, the
   compiled SQL, execution result and per-stage latency.

3. **Offline replay of a past live run** — `recompute_metrics_offline.py`
   Because every live row stores the exact intent the model produced, a change
   that touches **only the resolver or the semantic layer** (not the parser or
   its prompt) can be re-measured by replaying `mapper.resolve` over those
   captured intents — **no model call, no cost**. The model outputs are held
   fixed, so this is a *controlled* before/after of the deterministic change,
   and it is the appropriate, honest measurement for such a change. It does not
   re-execute SQL (that needs the database but no LLM), so execution-validity
   figures still come from a live or DB replay.

   This is why a new resolver-side metric does **not** require paying for
   another model run: capture the intent once, derive decision-level metrics
   offline forever.

## 3. Metrics (breadth), defined

Computed in `write_summary`; each is `{n, of, value%}`.

- `parser_success` — rows where the model returned a parseable intent.
- `supported_intent_exact` — of the 425 supported questions, how many parsed to
  the committed gold intent (parser fidelity, not a pass/fail of the answer).
- `supported_answer_rate` — of 425, how many reach ANSWER with the expected
  behaviour. **This must not fall when abstention is tightened** — it is the
  guard against trading real answers for refusals.
- `supported_execution_validity` — of 425, how many compiled and executed.
- `boundary_rejection_accuracy` — of the 75 boundary questions, how many were
  correctly refused *or* clarified.
- `boundary_rejected` / `boundary_clarified` — the split of that number, because
  "refuse" and "ask" are different responses to a user.
- `silent_substitution` — rows that reached ANSWER **while carrying a credible
  unmapped concept**, i.e. an absent value was replaced by a plausible one.
  This is the defect the thesis is about; the target is **0**.

## 4. Methodological safeguards (enforced in `CLAUDE.md`)

- **Fix the implementation before freezing a number.** A metric taken while a
  known defect or coverage gap is open measures the gap, not the architecture.
- **A rejection metric is never reported without the answer metric that bounds
  it.** Refusing everything scores 100% on boundary rejection alone; the pair
  is what means something.
- **A pass/fail check must test the claim, not a proxy.** The report-suite
  check ("did SQL compile?") is only a gate; the **differential** ("does the
  SQL return the same rows as nopCommerce's own report?") is the test that is
  quoted for fidelity. Five of the twenty once passed the compile gate while
  being silently wrong — which is exactly why the differential exists.

## 5. Reproducing the numbers

```bash
# breadth — end-to-end, live parser (needs .env: LLM creds + MySQL)
python3 evaluation_dataset/run_nopcommerce_500_live_benchmark.py

# breadth — resolver-side metrics for free, from a past run's captured intents
python3 evaluation_dataset/recompute_metrics_offline.py

# breadth — which questions changed outcome between two runs
python3 evaluation_dataset/diff_live_benchmark.py --new <new_results.json>

# breadth — no-LLM regression gate (committed intents)
python3 evaluation_dataset/verify_nopcommerce_500_dataset.py

# fidelity — compile, then compare result sets against nopCommerce's reports
python3 evaluation_dataset/verify_report_suite.py
python3 evaluation_dataset/verify_report_differential.py
```

See `RUNBOOK_item9.md` for the step-by-step re-measurement after the
silent-substitution fix (supervisor item 9).

## 6. Files in this directory

| File | Role |
|---|---|
| `nopcommerce_500_natural_questions.json` | the 500-question set: prompt, committed intent, expected outcome, capability |
| `run_nopcommerce_500_live_benchmark.py` | live end-to-end breadth run |
| `recompute_metrics_offline.py` | replay resolver metrics from a past run, no LLM |
| `diff_live_benchmark.py` | outcome diff between two runs |
| `verify_nopcommerce_500_dataset.py` | no-LLM regression gate |
| `nopcommerce_report_semantics.json` / `nopcommerce_report_oracles.json` | the 20 reports and nopCommerce's own reference SQL |
| `verify_report_suite.py` / `verify_report_differential.py` | fidelity: compile, then result-set comparison |
| `run_500_baseline_llm.py` | same questions, same model, no semantic layer (baseline) |
| `woocommerce_study2_dataset.py` | Study 2 (second schema): 32 answerable + 21 boundary WooCommerce questions with oracle SQL |
| `woocommerce_study2.py` | Study 2 runner: `--mode deterministic` (no LLM) and `--mode live` (full pipeline) |
| `woocommerce_port_validation.py` / `woocommerce_port_live.py` | offline and live 10-question port differential against WooCommerce Analytics |
| `*_results.json` | committed run outputs |
| `RUNBOOK_item9.md` | re-measurement steps for the item-9 fix |

### Study 2 — cross-schema generalization (WooCommerce)

A second, independently authored schema. The semantic layer is driven through
the same compiler and the live parser is unchanged from nopCommerce.

```bash
# second schema loaded into a LOCAL MySQL (PII never leaves the box; see note below)
python3 evaluation_dataset/woocommerce_study2.py --mode deterministic   # no-LLM regression gate
python3 evaluation_dataset/woocommerce_study2.py --mode live            # full pipeline
```

Committed results (`woocommerce_study2_results.json`): answerable **32/32**
matched the oracle, boundary **21/21** refused (19 reject, 2 clarify), none
answered. The WooCommerce dump holds real customer PII, so it is loaded only
into a local database for evaluation; no question emits a per-customer row, and
every committed result file is scanned to confirm it carries no row-level data.
