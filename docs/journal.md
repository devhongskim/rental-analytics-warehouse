# Journal

## 2026-11-28: Phase 0, setup
- **Built:** repo layout, Pagila in Docker on port 5433, Python 3.11 venv, connection check script.
- **Problem avoided:** Git on Windows converts line endings to CRLF. Pagila's container runs a
  .sh startup script, and CRLF line endings break shell scripts on Linux, which would have
  stopped the data load. Cloned with `-c core.autocrlf=false` to keep the original line endings.
- **Noticed:** 51,805 rentals but 51,061 payments. Resolved in Phase 1 (see 2026-11-30).

## 2026-11-29 to 2026-11-30: Phase 1, source profile
- **Built:** docs/source_profile.md: keys, row counts, last_update coverage, change pattern and
  date ranges for 12 tables.
- **Found:** films have 2-3 categories each in this Pagila version (older versions had one),
  so joining film to category would double- or triple-count revenue.
- **Found:** 29% of payments are dated before their rental. Decided to flag rather than fix,
  since there is no way to tell which date is wrong.
- **Resolved the Phase 0 question:** 749 rentals have no payment, and one rental (4591) has
  6 payments from 6 different customers, which accounts for the 5 extra payments.
- **Found:** 116 return dates capped at the dataset's last second, and a batch of 182 rentals
  from 2022-02-14 that were never returned.
- **Tested the last_update trigger** by editing a customer's email, and listed what watermark
  extraction cannot see (deletes, intermediate changes, edits to related tables).

## 2026-12-08: Phase 1, simulator
- **Built:** simulator/simulate.py with 9 events in one transaction per run, a --seed option,
  a JSON run summary, and 7 pytest tests for the pure planning functions.
- **Problem:** the simulator hung with no error. **Cause:** Docker Desktop was not running, so
  the connection attempt waited forever. **Fix:** added `connect_timeout=10` so a missing
  database fails within 10 seconds with a clear error.
- **Expected a failure that did not happen:** inserting a payment dated today should need a
  monthly partition that might not exist. It worked because pg_partman pre-creates about four
  months of future partitions. Once the calendar passes the newest partition, inserts will fail
  with `no partition of relation "payment" found for row`, and the fix is
  `SELECT partman.run_maintenance();`.
- **Noticed:** after a simulator run, customer 558 had been moved to a new address but showed
  `active = 0` while `activebool = true`. The simulator only moved 558. It never changed the
  active flags, so the contradiction was already in the source.
- **Investigated:** grouped all customers by both flags. 43 of 999 (4.3%) disagree: 32 are
  `activebool = true, active = 0` and 11 are `activebool = false, active = 1`.
- **Root cause in my code:** the simulator selected "active" customers using `activebool`
  alone, so it treated customers the legacy `active` column marks inactive as active, and could
  have let them rent.
- **Fix:** both customer queries now require `activebool AND active = 1`. Deactivation already
  sets both flags, so the simulator never creates new contradictions.
- **Lesson:** when a source has two columns for the same fact, check that they agree before
  trusting either one. Documented the finding and decision in source_profile.md. It becomes a
  warning-level test in Phase 5.
- **Checkpoint passed:** two seeded runs raised the rental count from 51,830 to 51,870 (+40,
  matching the summaries), with 0 returned rentals whose last_update was not after rental_date.

## 2026-12-17 to 2026-12-18: Phase 2, extract and load
- **Built:** incremental extract to Parquet for 12 tables with three strategies (incremental
  on last_update, append on payment_id, full copy for small reference tables), a watermark
  file, an audit record per run, and 21 pytest tests.
- **Bug: inconsistent audit schema.** The first run's audit had watermark_from empty for every
  table, so Arrow typed the column as "NULL". The second run's audit typed it as text, and
  DuckDB could not read both files together. **Fix:** declared an explicit schema for the
  audit file. Data files can have the same issue (a column that is all NULL in one file);
  that is handled in Phase 3, where staging casts every column to an explicit type.
- **Bug: the crash drill passed for the wrong reason.** The crashed run and the recovery run
  started in the same second, got the same load ID, and the recovery run silently overwrote
  the crashed run's files. No data was lost, but the "never modify landed files" rule was
  broken without any error. Found it by noticing one folder where there should have been two.
  **Fix:** microsecond load IDs, plus a guard that refuses to overwrite an existing landed file.
- **Gotcha: DuckDB adds columns from folder names.** Folders named `load_id=...` are read as
  Hive partitions, and DuckDB adds a load_id column automatically. That made every row look
  unique and hid duplicates. **Fix:** hive_partitioning=false when reading the landing zone.
- **Lesson:** a passing check is not the same as a correct one. Read the numbers and make sure
  each one is explained before calling a test done.

## 2026-12-19: Phase 3, dbt foundations
- **Built:** a dbt project reading the landing zone directly with DuckDB, 12 staging models
  and 37 tests (unique, not_null, relationships, plus one custom test that each film-category
  pair appears once).
- **How duplicates are removed:** every staging model keeps one row per key with
  `qualify row_number() over (partition by <key> order by last_update desc, _load_id desc) = 1`.
  That removes both exact duplicates (from the crash drill and the overlap window) and older
  versions of changed rows.
- **How the NULL-typed columns are fixed:** every column is cast to an explicit type, so a
  column that was entirely empty in some Parquet file still gets the right type.
- **One source definition for all tables:** `_sources.yml` uses `{name}` in the file path,
  so one line points dbt at every table's folder.
- **Decision:** staging keeps both customer active flags as they are. Combining them into one
  is_active rule is business logic and belongs in dim_customer (Phase 4).
- **Noted:** dbt warns that the marts config applies to nothing yet. Expected until Phase 4.
- **Pinned all package versions** in requirements.txt (psycopg 3.3.9, pyarrow 26.0.1,
  duckdb 2.0.1, dbt-core 1.12.6, dbt-duckdb 1.11.1, ...). An unpinned install could pull
  newer versions that behave differently: newer DuckDB already removed `fetchone()` from
  query results. Pinning means anyone who clones the repo gets exactly what was tested.

## 2026-12-22: Phase 4, star schema and history
- **Built:** a star schema in four chunks. Type 1 dimensions (dim_date, dim_store,
  dim_staff); Type 2 dimensions two ways (dim_customer from a dbt snapshot, dim_film from
  landed versions); a bridge table for films with 1-3 categories; incremental fact tables
  (fct_rental, fct_payment) with point-in-time joins; and analyses answering the design's
  business questions. 97 checks pass.
- **Design first:** wrote docs/model_design.md (grains, dimension types, bus matrix,
  business questions) before any SQL.
- **Point-in-time joins:** events join to the dimension version valid when they happened,
  using half-open windows. Tests check that versions never overlap or leave gaps, that each
  customer and film has exactly one current version, and that fact counts equal staging
  counts (catching any event that matched zero or two versions).
- **Time zones:** a small macro converts timestamps to the UTC date, so an event's date does
  not depend on the time zone of the computer running dbt.
- **Proof that history matters:** revenue by city "at the time" vs "today" differed for 7
  cities, fully explained by 4 customers who moved. Grand totals were identical.
- **Found: one city holds 39% of customers.** San Juan Bautista Tuxtepec carried about
  $28,600 of revenue. 395 customers, each with a different address, all pointing to that
  city, with IDs from 425 to 999. Likely a data-generation artifact. Added to the source
  profile.
- **Honest result:** the late-return rate is about 53% for every film rating. No signal,
  because return dates in this dataset are randomly generated.
- **Lesson:** a check that looks right can still hide something. The city query worked, but
  one city carrying a sixth of all revenue was worth investigating.

## 2026-12-25: Phase 5, tests, reconciliation and CI
- **Built:** generic tests on every mart key and relationship; singular tests (no return
  before rental, no negative payments); 5 data-quality warnings, one per source-profile
  finding; 2 unit tests (the late flag, and film validity periods built with LEAD); and
  reconciliation against the extract's audit record.
- **Warnings instead of fixes:** known source issues are watched, not hidden. Each build
  reports their counts, and they matched the source profile exactly.
- **Measured the blind spot:** deleting one payment left the warehouse 1 payment and $4.99
  higher than the source. Split payment reconciliation in two: fewer payments than the source
  (lost data) fails the build; more (deleted in source) warns. Decision in ADR-004.
- **Noticed:** rentals without payment went from 749 in the source profile to 750, because of
  a payment deleted by an earlier simulator test.
- **CI:** GitHub Actions runs pytest, then builds the warehouse twice on a hand-designed
  fixture (3 customers, 3 films, 5 rentals, then a move, a price change, a return and 2 new
  rentals), and checks 12 known answers. About 50 seconds per push.
- **Bug in my own setup:** the first version of ci.yml would not parse, because
  `--vars '{landing_path: ci_landing}'` contains a colon followed by a space, which YAML reads
  as a new key. Fixed with a `run: |` block.
- **Protected the real warehouse:** CI uses its own target (ci_rental_dw.duckdb). Running the
  fixture against the real warehouse would have made the snapshot record fake customers as
  history, which cannot be undone.
- **Proved CI works:** planted a bug on a branch (late flag > changed to >=). CI went red, the
  unit test named the problem, and dbt skipped building fct_rental. main stayed green.

## 2026-12-26: Phase 6, orchestration and operations
- **Built:** an Astro Airflow project (Airflow 3) with one DAG, rental_warehouse_daily: extract,
  dbt build, reconcile. Daily schedule, catchup off, max one active run, 2 retries, a Slack
  failure callback. The pipeline runs in its own virtual environment inside the image.
- **Setup issues avoided:** moved Astro's Postgres to port 5435 (5432 is taken by local
  Postgres). Inside containers the source is reached at host.docker.internal:5433.
- **Real incident on the first run:** surrogate keys hash timestamps as text, and the text
  depends on the time zone, so keys built in the UTC container did not match facts built on
  Windows. Relationship tests caught it. Fixed by pinning DuckDB to UTC and rebuilding facts.
- **Drills:** schema change (added column silent, renamed column loud), crash and retry (no
  duplicate facts), a bad row (reached fct_payment before its test failed), and deletes (all
  green; only a warning). Four postmortems written.
- **Added a drill switch:** a DAG parameter, fail_after_write, crashes the extract on its first
  try only, so retries can be tested on demand.
- **Lessons:** retries fix temporary problems, not bad data. Tests should sit as early as
  possible. A warning only works if someone sees it, so alerting needs to cover warnings too.

## 2026-12-26: Phase 7, Snowflake
- **Built:** setup.sql (XSMALL warehouse, 60 s auto-suspend, 10-credit resource monitor,
  transformer role, key-pair service user pinned to UTC), a PUT + COPY INTO loader, and a
  snowflake dbt target.
- **Result:** the dbt project ran unchanged on Snowflake, same test results as DuckDB. Two full
  cycles green, fct_rental 52,090 = source. Loader rerun loaded 0 files.
- **Surprise:** incremental was slower and scanned more than a full rebuild (2.62 s vs 1.61 s,
  5.12 MB vs 2.10 MB). The MERGE reads the new rows plus the whole target table, and at this
  size the overhead wins.
- **Extras:** zero-copy clone of the whole database in 25 s; Time Travel to recover from a bad
  update.
- **Lessons:** portability was earned in Phase 4 by using dbt's macros. Measure before
  assuming incremental is faster.