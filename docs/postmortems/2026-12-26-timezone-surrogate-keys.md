# Postmortem: surrogate keys changed when dbt ran in a container

**Date:** 2026-12-26 · **Type:** real incident (not planned)

## Summary
The first Airflow run of dbt failed: every fact row pointed to a customer_key or film_key that
no longer existed in its dimension. Surrogate keys are hashes of text, and a timestamp turns
into different text depending on the computer's time zone. Keys built on Windows (New York
time) did not match keys rebuilt in the Airflow container (UTC).

## Timeline (America/New_York)
- **20:55** The DAG was unpaused; a scheduled run started automatically.
- **20:56** extract_load succeeded. dbt_build failed: 3 relationship tests.
- **~20:58** Root cause found in warehouse/logs/dbt.log.
- **~21:00** Fix applied (DuckDB time zone pinned to UTC) and fact tables rebuilt with --full-refresh.
- **21:05** dbt_build succeeded on its third try; the next run was green end to end.

## Impact
No wrong data reached users: the tests failed the build, so reconcile never ran. Without the
relationship tests, every join from facts to customer and film dimensions would have returned
no rows.
- relationships fct_rental.customer_key: 51,975 failing rows
- relationships fct_rental.film_key: 51,975 failing rows
- relationships fct_payment.customer_key: 51,165 failing rows

## Root cause
dim_customer and dim_film keys are generate_surrogate_key over an ID and a timestamp
(valid_from / version_at). The macro casts the timestamp to text, which uses the session time
zone: `2026-01-09 19:00:00-05` on Windows, `2026-01-10 00:00:00+00` in the container. The
dimensions are rebuilt every run, so their keys changed; the incremental fact tables kept the
keys they were built with.

## How it was detected
Relationship tests on the fact tables failed the dbt_build task. The Airflow log only said the
command failed; the cause was in dbt's own log.

## Resolution
Set `TimeZone: "UTC"` in warehouse/profiles.yml for every target, then ran
`dbt build --full-refresh` once so the fact tables were rebuilt with consistent keys. Snapshots
are not affected by --full-refresh, so customer history was kept.

## What would prevent it
- Never build keys from timestamps cast to text without a fixed time zone. Pin the session time
  zone, or convert explicitly to UTC first.
- Run CI on a machine set to a different time zone from development, so environment-dependent
  results show up before production.
- Lesson: "works on my machine" can come from settings, not just code.