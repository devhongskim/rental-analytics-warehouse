# rental-analytics-warehouse

A change-aware analytics warehouse built from a live PostgreSQL source (Pagila, a DVD-rental
database). A simulator generates business activity in the source; an incremental extract
lands the changes as Parquet; dbt models them into a star schema with history.

**Status:** in progress. Phase 1 of 8 complete (source profile and change simulator).

## Documentation
- [Source profile](docs/source_profile.md): how each source table behaves, and the data
  quality issues found before building the pipeline
- [Notes](docs/notes.md): design explanations by phase
- [Journal](docs/journal.md): what was built, what broke, and how it was fixed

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

## Tests
```powershell
pytest -v
```