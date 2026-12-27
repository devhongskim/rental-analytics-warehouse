# Change-Aware Analytics Warehouse

[![CI](https://github.com/devhongskim/rental-analytics-warehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/devhongskim/rental-analytics-warehouse/actions/workflows/ci.yml)

## At a glance
A warehouse built from an operational PostgreSQL database (Pagila, a DVD rental business) that
keeps changing every day. It extracts only what changed, lands it as Parquet, and builds a dbt
star schema with full history, on DuckDB locally and Snowflake in the cloud, orchestrated by Airflow.

**Stack:** Python · PostgreSQL · Parquet · dbt · DuckDB · Snowflake · Airflow · GitHub Actions

**Measured results**
- **Reruns are safe.** A crashed extract retried by Airflow landed 270 duplicate rows and created
  0 duplicate facts. Rerunning the Snowflake loader loads 0 files. ([postmortem](docs/postmortems/2026-12-26-drill-failed-load.md))
- **One project, two engines, same answers.** The dbt project ran unchanged on Snowflake, with
  the same test results as DuckDB (PASS=109, WARN=5) and identical fact counts. ([ADR-006](docs/adr/006-two-engines.md))
- **Warehouse matches source.** After two change cycles on Snowflake, fct_rental = 52,090 = the
  source's count; a reconciliation step checks this on every run. ([notes](docs/notes.md))
- **90 data tests + 2 unit tests + reconciliation**, run in CI on a hand-built fixture with known answers.

## Architecture
```mermaid
flowchart LR
    SIM[Change simulator] -->|new rentals, returns,<br/>moves, price changes, deletes| PG[(Pagila<br/>PostgreSQL)]
    PG -->|watermark extract| LZ[Parquet landing zone<br/>+ audit records]
    LZ -->|read in place| DUCK[(DuckDB)]
    LZ -->|PUT + COPY INTO| SNOW[(Snowflake)]
    DUCK --> DBT[dbt: staging → snapshot → marts → tests → reconciliation]
    SNOW --> DBT
    AF[Airflow DAG<br/>daily] -.-> PG
```

```mermaid
erDiagram
    fct_rental }o--|| dim_customer : "customer_key (version at rental time)"
    fct_rental }o--|| dim_film : "film_key (version at rental time)"
    fct_rental }o--|| dim_store : store_key
    fct_rental }o--|| dim_staff : staff_key
    fct_rental }o--|| dim_date : date_key
    fct_payment }o--|| dim_customer : customer_key
    fct_payment }o--|| dim_date : date_key
    dim_film ||--o{ bridge_film_category : "film_id (weighted)"
```

- **Facts:** fct_rental (one row per rental, updated when returned), fct_payment (one row per payment).
- **Type 2 history:** customers through a dbt snapshot; films derived from every landed version
  with window functions. Facts join to the version that was valid at the time of the rental.

## Run it locally in five minutes
No cloud account and no Docker. Uses DuckDB and the CI fixture, the same steps CI runs.
```powershell
git clone https://github.com/devhongskim/rental-analytics-warehouse.git
cd rental-analytics-warehouse
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

cd warehouse
dbt deps --profiles-dir .
python ../scripts/make_ci_fixture.py --step 1
dbt build --profiles-dir . --target ci --vars '{landing_path: ci_landing}'
python ../scripts/make_ci_fixture.py --step 2
dbt build --profiles-dir . --target ci --vars '{landing_path: ci_landing, ci_fixture: true}'
```
The second build adds a day of changes and checks known answers (a customer who moved, a film
whose price changed, a rental that was returned).

The full pipeline against a live Pagila database, Airflow and Snowflake is described in the
[runbook](docs/runbook.md).

## Results
| Measurement | Result | Source |
|---|---|---|
| Crash and retry | 270 duplicate landed rows → 0 duplicate facts | [drill 2](docs/postmortems/2026-12-26-drill-failed-load.md) |
| Loader rerun | 0 files, 0 rows | `python -m extract_load.load_snowflake` twice |
| Same project on Snowflake | PASS=109 WARN=5, identical to DuckDB | `dbt build --target snowflake` |
| fct_rental: full rebuild vs incremental (Snowflake) | 1.61 s vs 2.62 s | `target/run_results.json` |
| Data scanned, fct_rental | 2.10 MB vs 5.12 MB | Snowflake query history |
| Credits per daily run | ~0.03 (calculated) | XSMALL, 60 s minimum + 60 s auto-suspend |
| Zero-copy clone of the database | 25 s, no extra storage | `create database ... clone` |

At this size the incremental MERGE is slower than a full rebuild; [notes](docs/notes.md) explain
why and when that flips.

![Query Profile for fct_rental](docs/images/snowflake_query_profile.png)
![CI catching a broken test, then passing](docs/images/ci_red_and_green.png)

## Design decisions
- [ADR-001](docs/adr/001-watermark-extraction.md): watermark extraction before log-based change capture
- [ADR-002](docs/adr/002-landing-zone.md): immutable Parquet landing zone between source and warehouse
- [ADR-003](docs/adr/003-two-ways-to-keep-history.md): two ways to keep history (snapshot vs derived from the change log)
- [ADR-004](docs/adr/004-deleted-rows.md): deleted rows are warned about and documented, not hidden
- [ADR-005](docs/adr/005-dbt-under-airflow.md): dbt in its own environment, called by Airflow
- [ADR-006](docs/adr/006-two-engines.md): DuckDB for development and CI, Snowflake in the cloud

## Known limits
- **Hard deletes are not captured.** The watermark only sees new or changed rows. Deleted
  payments stay in the warehouse; a reconciliation warning reports them (ADR-004).
- **Warnings don't alert.** The DAG alerts on failures only, so the deletes warning can go unseen (drill 3).
- **Customer history lives in the snapshot.** Deleting the warehouse file loses it; film history
  can be rebuilt from the landing zone.
- **New source columns are ignored silently.** Columns are listed explicitly; a renamed column fails loudly.
- **Tests run after a model is built**, so a bad row can reach a fact table before its test fails (drill 2).
- **CI covers DuckDB only.** The Snowflake target ran on a trial account and can be rebuilt with
  `warehouse/snowflake/setup.sql`.

## Operations
- Airflow: `cd airflow` then `astro dev start` (UI at http://localhost:8080). Needs `airflow/.env`
  with the source connection (`SOURCE_DB_HOST=host.docker.internal`, port 5433).
- [Runbook](docs/runbook.md): what to do when the pipeline fails
- Postmortems: [time zone keys (real incident)](docs/postmortems/2026-12-26-timezone-surrogate-keys.md) ·
  [schema change](docs/postmortems/2026-12-26-drill-schema-change.md) ·
  [failed load and bad row](docs/postmortems/2026-12-26-drill-failed-load.md) ·
  [source deletes](docs/postmortems/2026-12-26-drill-source-deletes.md)

## More
[Source profile](docs/source_profile.md) · [Model design](docs/model_design.md) ·
[Notes](docs/notes.md) · [Journal](docs/journal.md)