# ADR-001: Watermark-based incremental extraction

**Status:** Accepted

## Context
The pipeline must copy changes from the Pagila source into the warehouse without re-reading
every table on every run. Two common approaches: query for rows changed since the last run
(watermarks), or read the database's transaction log (log-based change data capture).

## Decision
Use watermarks. Each table uses one of three strategies:
- **incremental** on last_update, for tables whose rows are edited (customer, rental, film, ...)
- **append** on payment_id, for payment, which has no last_update and is never edited
- **full** copy every run, for four small reference tables

Each run freezes its upper bound from the database's clock at the start, rewinds the lower
bound (5 minutes, or 100 payment IDs) to catch late-committing transactions, and saves the
new watermark only after the data files and audit record are written.

## Consequences
- Simple: plain SQL queries, no extra infrastructure.
- At-least-once delivery: the rewind and crash recovery can land the same row twice.
  Duplicates are removed downstream, in staging.
- **Cannot see deletes.** A deleted row leaves nothing to query.
- **Cannot see intermediate changes.** If a row changes twice between runs, only its latest
  state is captured.
- Depends on the source's last_update trigger firing on every update.

## Alternatives considered
**Log-based change data capture (e.g. Debezium on the Postgres write-ahead log).** Captures
deletes and every intermediate change, but needs a Kafka cluster and connector setup before
any modeling work can start. Kept as a stretch goal.