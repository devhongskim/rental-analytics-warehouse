# rental-analytics-warehouse
[![CI](https://github.com/devhongskim/rental-analytics-warehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/devhongskim/rental-analytics-warehouse/actions/workflows/ci.yml)

A change-aware analytics warehouse built from a live PostgreSQL source (Pagila, a DVD-rental
database). A simulator generates business activity in the source; an incremental extract
lands the changes as Parquet; dbt models them into a star schema with history.

**Status:** in progress. Phase 5 of 8 complete (source profile, change simulator,
incremental extract and load, dbt staging, star schema with Type 2 history, tests,
reconciliation and CI).

## Documentation
- [Source profile](docs/source_profile.md): how each source table behaves, and the data
  quality issues found before building the pipeline
- [Model design](docs/model_design.md): fact grains, dimensions and how history is kept
- [Notes](docs/notes.md): design explanations by phase
- [Journal](docs/journal.md): what was built, what broke, and how it was fixed
- [Decision records](docs/adr/): why the pipeline is built the way it is

## Local setup

### 1. Source database (Pagila in Docker)
```powershell
git clone -c core.autocrlf=false https://github.com/devrimgunduz/pagila.git
cd pagila
git checkout 6ea53f8
```
In `docker-compose.yml`, change the pagila port mapping from `5432:5432` to `5433:5432`, then:
```powershell
docker compose up -d --build pagila
```
The first start loads the data and takes a few minutes. `core.autocrlf=false` keeps the
repository's shell scripts in Linux line-ending format; on Windows, Git would otherwise
convert them and the container's data load would fail.

### 2. Python environment (Python 3.11)
```powershell
py -3.11 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
Copy `.env.example` to `.env` and fill in the password from Pagila's `docker-compose.yml`.

### 3. Check the connection
```powershell
python scripts/check_source.py
```
On a freshly loaded database: customer 999, film 1,000, rental 51,805, payment 51,061,
inventory 4,581. The counts change once the simulator has run.

## Simulating business activity
Each run applies a burst of changes to the source in a single transaction: new rentals and
payments, returns, email changes, customer moves, deactivations, price changes and new
customers. A summary of every run is saved to `simulator/runs/`.
```powershell
python simulator/simulate.py --seed 42             # default volumes
python simulator/simulate.py --rentals 50 --seed 7 # override a volume
python simulator/simulate.py --with-deletes        # also void one payment
python simulator/simulate.py --help                # all options
```
The same seed on the same starting data makes the same choices, so any run can be repeated.

## Extracting changes
```powershell
python -m extract_load.run
```
The first run lands every table's full history in `landing/`. Later runs land only rows
changed since the previous run. Each run writes an audit record in `landing/_audit/`.
Check that nothing was lost:
```powershell
python -m scripts.check_landing rental rental_id
```

## Building the warehouse
```powershell
cd warehouse
dbt deps --profiles-dir .     # first time only: installs dbt_utils
dbt build --profiles-dir .
```
Builds staging models, a star schema (dim_date, dim_customer, dim_film, dim_store,
dim_staff, fct_rental, fct_payment, bridge_film_category) and runs the tests.
dim_customer keeps history with a dbt snapshot; dim_film rebuilds history from the landing
zone. See [model design](docs/model_design.md) and
[ADR-003](docs/adr/003-two-ways-to-keep-history.md).

Example questions, in `warehouse/analyses/`:
```powershell
dbt show --select revenue_by_city_then_vs_now --profiles-dir .
dbt show --select city_difference_explained --profiles-dir .
```

## Tests and CI
Every `dbt build` runs:
- **90 data tests:** unique and not-null keys, relationships from every fact to its
  dimensions, accepted values, and custom rules (no overlapping history versions, facts match
  staging counts, no negative payments)
- **5 data-quality warnings:** known source issues from the [source profile](docs/source_profile.md),
  reported with counts on every build
- **3 reconciliation checks:** warehouse row counts and payment totals against what the source
  reported at extract time ([ADR-004](docs/adr/004-deleted-rows.md) covers deleted rows)
- **2 unit tests:** the late-return flag and the film validity periods, on hand-written rows

Python tests:
```powershell
pytest -v
```

**CI** (GitHub Actions) runs on every push: pytest, then `dbt build` twice on a small
hand-designed fixture (`scripts/make_ci_fixture.py`), where every right answer is known. The
second build exercises the snapshot and incremental loading, and a CI-only test checks 12
known answers. About 50 seconds.

A bug planted on a branch (the late flag changed from `>` to `>=`) turned CI red:

![CI red on the branch with the planted bug, green on main](docs/images/ci_red_and_green.png)