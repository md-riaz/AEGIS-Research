# Runbook — Item 9 Part B/C: live re-run after the silent-substitution fix

Prereq: a fresh LLM API key (old one is compromised — rotate first), `.env` with LLM creds + MySQL connection, and the seeded DB running (`docker compose up -d db`).

## 1. Run (only the live benchmark; item 9 did not change the compiler)
```
python3 evaluation_dataset/run_nopcommerce_500_live_benchmark.py
```
Writes `evaluation_dataset/nopcommerce_500_live_benchmark_results.json`.

## 2. Metrics to read (in the JSON's `metrics`)
- `supported_answer_rate` (of 425) — MUST NOT drop vs the previous run (false-refusal guard).
- `boundary_rejected` + `boundary_clarified` (of 75) — the clarify/reject split.
- `silent_substitution` — expected 0 (answered despite a credible unmapped concept).
- Out-of-scope answered should fall from 3/75 to ~1/75 (only the malformed parser reply, NQ432).

## 3. Verify
- `python3 evaluation_dataset/diff_live_benchmark.py --new evaluation_dataset/nopcommerce_500_live_benchmark_results.json` against the previous committed file (via git) — confirm only the carrier questions NQ447 / NQ472 flipped (answer -> reject/clarify).
- Confirm NQ447 and NQ472 now resolve to reject/clarify; NQ432 is the only parser error.

## 4. Files with hard-coded numbers to update by hand (JSON does NOT drive these)
- `docs/AEGIS_Manuscript.md` — §6.3 carrier paragraph, the "3/75" results-table row, §4.5/§8, abstract if shifted.
- `docs/scripts/thesis_book_generator/ch5.py` — carrier narrative and the "3/75" table row.
- `docs/scripts/generate_riaz_presentation.py` — the baseline slide "3/75 (4.0%)" literal and the Limitations slide carrier "by design" paragraph.

## 5. Rebuild + commit
```
python3 docs/scripts/build_jiis_submission.py            # paper
python3.13 docs/scripts/generate_riaz_presentation.py    # deck (then regenerate the PDF)
```
Commit the regenerated artifacts and the new results JSON. Tracked in issues #45 (run) and #46 (written updates).
