# Runbook: rental_warehouse_daily

For an engineer who has never seen this project, paged at 2 a.m.

## What it does
Once a day, Airflow copies rows that changed in the Pagila source database into a Parquet
landing zone, then dbt builds a star schema from them and runs about 115 checks. A final task
compares the warehouse against what the source reported.

**Healthy looks like:** all three tasks green (extract_load, dbt_build, reconcile), and the
reconcile log showing only the known warning about payments deleted in the source.

## Starting and stopping
From `airflow/`: `astro dev start` and `astro dev stop`. UI: http://localhost:8080.
Pagila must be running in Docker (port 5433). Astro's own Postgres uses port 5435.

## Reading a failure
- The last lines of an Airflow task log only say "Bash command failed." Scroll up, or search
  the log for `Error` or `does not exist`, to find the real cause.
- Do not filter the log to ERROR level: the pipeline's own errors are logged as INFO.
- For dbt failures, `warehouse/logs/dbt.log` has the full output, including which tests failed.

## Re-running a failed day
Fix the cause, then press Trigger (or clear the failed task in the UI). This is safe:
- The watermark only moves after a fully successful extract, so a re-run re-reads the same window.
- Re-landed rows are duplicates in the landing zone; staging keeps one row per key.
- Fact tables use unique_key, so re-processed rows replace their old row.

## Rebuilding the warehouse from the landing zone
Pause the DAG, then from `warehouse/`:
```
dbt build --full-refresh --profiles-dir .
```
This rebuilds every table from the landing zone. Customer history lives in the snapshot, which
--full-refresh does not touch. If `rental_dw.duckdb` itself is deleted, customer history is lost
(ADR-003); film history is rebuilt from the landing zone.

## Re-extracting a table from the source
Pause the DAG. In `landing/_state/watermarks.json`, remove that table's entry, and save. The
next run extracts the table's full history. The re-landed rows are duplicates of what is
already there; staging removes them. Never delete landed files to "clean up."

## Known failures
| Symptom | Likely cause | Fix |
|---|---|---|
| extract_load: `connection refused` / timeout | Pagila container stopped, or Docker Desktop closed | Start Docker and the pagila container; re-run |
| extract_load: `column "..." does not exist` | Source schema changed (a column renamed or dropped) | Update extract_load/config.py and the staging model; re-run |
| extract_load: `no partition of relation "payment"` | The payment table has no partition for this month | In the source: `SELECT partman.run_maintenance();` then re-run |
| dbt_build: relationships tests fail on fact keys | Surrogate keys built under a different time zone | Check `TimeZone: "UTC"` in profiles.yml; `dbt build --full-refresh` |
| dbt_build: a test such as assert_no_negative_payments fails | Bad data in the landing zone | Find the row; fix the source or landing file; rebuild the affected incremental model with --full-refresh |
| dbt_build: `Could not set lock on file` | dbt running on the host and in Airflow at the same time | Stop the other process; only one writer at a time |
| reconcile: recon_payments_missing fails | Warehouse has fewer payments than the source: data was lost | Treat as serious. Compare the latest audit record with fct_payment; re-extract payment |
| reconcile: green with a recon_payments_deleted_in_source WARN | Payments deleted in the source (known limit, ADR-004) | No action needed unless the count jumps |
| A new source column never appears in the warehouse | Columns are listed explicitly in config.py | Add it to config.py and the staging model if it is needed |

## Postmortems
See `docs/postmortems/`.