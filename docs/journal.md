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