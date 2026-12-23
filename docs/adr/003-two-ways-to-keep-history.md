# ADR-003: Two ways to keep history

**Status:** Accepted

## Context
dim_customer and dim_film must keep history (Type 2), so that an event joins to the version
that was valid when it happened. dbt offers snapshots; the landing zone also keeps every
extracted version of every row.

## Decision
- **Customers: a dbt snapshot** of int_customer_location (customer joined to address, city
  and country). The history being tracked spans four tables, and snapshotting the joined
  result is far simpler than lining up four separate version histories by date.
- **Films: computed from the landing zone.** Price lives in one table, and the landing zone
  already holds every version of it. stg_film_versions keeps every distinct version, and
  dim_film uses LEAD() to set each version's end to the next version's start.

## Consequences
| | Snapshot (customers) | From landing (films) |
|---|---|---|
| Code | Small config file | Written by hand |
| History before it started | None: only changes it saw | Every version ever landed |
| Delete the warehouse | History is lost | History is rebuilt |
| Changes between runs | Misses changes between dbt builds | Misses changes between extracts |
| Storage | One row per version | Every extracted copy |

Observed: a film price change from three days before dim_film was first built still
appeared as a version, because it was in the landing zone. A snapshot cannot do that.

## When to choose which
The landing method is better when every version is landed and the history lives in one
table. A snapshot is better when there is no landing history to rebuild from, or the tracked
record is a combination of tables.