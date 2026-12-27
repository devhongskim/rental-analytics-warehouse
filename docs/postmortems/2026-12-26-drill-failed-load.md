# Postmortem: a load fails halfway, and a bad row arrives (drill 2)

**Date:** 2026-12-26 · **Type:** planned failure drill

## Summary
**2A:** the extract crashed after writing its data files, and Airflow's retry repeated the same
window. No fact rows were doubled. **2B:** a payment with a negative amount was put into the
landing zone. The test caught it, but only after the row had been loaded into fct_payment.

## Timeline (America/New_York)
- **2A, ~21:20** Simulator run (seed 90), then the DAG triggered with
  `{"fail_after_write": true}`: the extract crashes on its first try only.
- **2A** Try 1 failed ("Simulated crash"); try 2 succeeded; dbt_build and reconcile green.
- **2B, ~21:30** One bad payment (id 99999999, -$5.00) written to the landing zone. DAG triggered.
- **2B** dbt_build failed on assert_no_negative_payments, three times (retries), then for good.
- **2B, 21:37** Confirmed the bad payment was in fct_payment.
- **2B, 21:41** Drill file deleted, fct_payment rebuilt with --full-refresh, DAG green.

## Impact
- **2A:** none. Landing held 52,410 rental rows (270 exact duplicates, 90 changed versions);
  staging and fct_rental held 52,050, equal to the source.
- **2B:** fct_payment held a payment of -$5.00 for about 10 minutes, understating revenue.
  Retries could not help: the bad row was still there each time.

## Root cause
- **2A:** expected behavior. The watermark is saved only after a successful run, so a retry
  re-reads the same window.
- **2B:** dbt builds a model before running that model's tests. A failing test stops models
  downstream, but the failing model's table already contains the bad row, and an incremental
  table keeps it even after the source file is fixed.

## How it was detected
- **2A:** by design, nothing to detect. Verified with fact counts against the source and
  check_landing.
- **2B:** assert_no_negative_payments failed the dbt_build task.

## Resolution
- **2A:** none needed.
- **2B:** removed the bad file and rebuilt fct_payment with `--full-refresh`.

## What would prevent it
- Test as early as possible: put the negative-amount check on stg_payment, so dbt stops before
  building fct_payment.
- Write-audit-publish: build into a hidden copy, test it, and publish only if every test passes.
- Retries help temporary problems (2A) but only delay the alert for bad data (2B).