# ADR-006: Two engines, DuckDB for development and CI, Snowflake for the cloud target

**Status:** Accepted

## Context
The project needs a fast, free engine for daily development and CI, and also needs to show it
runs on a cloud data warehouse, which most data engineering jobs use.

## Decision
- DuckDB stays the default target (dev, ci): free, local and fast at this size.
- Snowflake is a second target (`snowflake`) running the same dbt project. A loader
  (`extract_load/load_snowflake.py`) uploads landed Parquet to an internal stage and COPYs it
  into raw tables.
- Snowflake setup is code (`warehouse/snowflake/setup.sql`): XSMALL warehouse with 60 s
  auto-suspend, a 10-credit resource monitor, a least-privilege role, and a service user that
  signs in with a key pair only.
- Engine-specific SQL goes through dbt's cross-database macros or a macro with one version
  per engine (`to_utc_date`).

## Consequences
- Portability cost in the models: none. The first Snowflake build passed unchanged.
- Snowflake needs a load step that DuckDB doesn't, since DuckDB reads Parquet in place.
- Settings have to agree across engines: the session time zone is pinned to UTC on both.
- CI only covers DuckDB. A Snowflake-only break would show up only when that target is run.
- The Snowflake target ran on a trial account and can be rebuilt from setup.sql.