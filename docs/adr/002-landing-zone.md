# ADR-002: A file-based landing zone between source and warehouse

**Status:** Accepted

## Context
Extracted data could be loaded straight into the warehouse, or written to files first and
loaded from there.

## Decision
Write every extract to Parquet files in a landing zone, one folder per table per run:
`landing/<table>/load_id=<UTC timestamp>/<table>.parquet`. Every row carries two lineage
columns, _load_id and _extracted_at. Landed files are never modified or deleted.

## Consequences
- **Rebuildable:** if a transformation is wrong, the warehouse can be rebuilt from the landing
  zone without touching the source again.
- **History for free:** every extracted version of a row is kept, so changes such as film price
  history can be reconstructed later.
- **Traceable:** any warehouse row can be traced to the run and file it came from.
- **Engine-independent:** the same files can feed DuckDB locally and Snowflake later.
- Storage grows with every run, and duplicates accumulate (removed in staging).
- Immutability is enforced in code: files are written under a temporary name and renamed, and
  the writer refuses to overwrite an existing file.

## Alternatives considered
**Loading directly into the warehouse.** Fewer moving parts, but a bad transformation or load
would require re-extracting from the source, and earlier row versions would be lost.