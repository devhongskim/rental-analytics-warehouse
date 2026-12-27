# Postmortem: source schema changes (drill 1)

**Date:** 2026-12-26 · **Type:** planned failure drill

## Summary
Two changes were made to the source customer table. An added column passed silently; a
renamed column failed the pipeline immediately.

## Timeline (America/New_York)
- **21:11** `ALTER TABLE customer ADD COLUMN loyalty_tier text`. DAG triggered: all green.
- **21:12** `ALTER TABLE customer RENAME COLUMN email TO email_address`. DAG triggered.
- **21:13** extract_load failed: `psycopg.errors.UndefinedColumn: column "email" does not exist`.
  Two retries followed, 2 minutes apart.
- **~21:17** extract_load failed for good; dbt_build and reconcile marked upstream_failed.
- **21:18** Column renamed back and the added column dropped. DAG triggered: all green.

## Impact
- Added column: none visible. The new column was never extracted, and nobody was told.
- Renamed column: no new data for about 6 minutes. The marts kept the last good data
  (stale but correct). Nothing was lost: the watermark had not moved, so the recovery run
  picked up every change since the last success.

## Root cause
extract_load/config.py lists exact columns (never SELECT *). New columns are not requested;
missing columns make the query fail.

## How it was detected
- Added column: not detected.
- Renamed column: the extract's database error, then Airflow's failure state. The real error
  was in the middle of the task log, logged at INFO level, below the Airflow traceback.

## Resolution
Restored the source schema. In a real incident, the fix would be updating config.py and the
staging model for the new column name.

## What would prevent it
- Schema drift detection: compare the source's columns with config.py on each run, and alert
  when a column is added or removed, so a person decides what to extract.
- An agreement with the source team to announce schema changes in advance (a data contract).
- Failing loudly on a missing column is the right behavior and should stay.