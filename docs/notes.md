# Notes

Explain-it-back answers for each phase, in my own words.

## Phase 0: setup

**1. Why check out a specific commit of Pagila instead of the latest version?**
Pinning a commit makes the setup reproducible. Pagila changes between versions: the version
I use has 51,805 rentals, while an older copy I used before had about 16,000. "Latest" could
give a different dataset or even a different schema later. That would break the expected row
counts in my README and every source-to-warehouse comparison. With a pinned commit, anyone
who sets this up gets exactly the data I built against.

**2. Why is there both a `.env` and a `.env.example`?**
`.env` holds my real settings, including the database password. It is listed in `.gitignore`,
so it is never committed. `.env.example` is committed: it lists the same setting names with
the password left blank, so anyone who clones the repo knows which settings to fill in
without seeing my values.

**3. What does the `5433:5432` port mapping mean?**
The left number is my computer's port and the right number is the container's port. My own
PostgreSQL already uses 5432 on my computer, so two databases cannot both listen there.
Docker forwards anything sent to localhost:5433 on my computer to port 5432 inside the
container, where Pagila's Postgres listens as normal.

## Phase 1: source and simulator

**1. Why should one simulator run be a single transaction?**
So a run either happens completely or not at all. If the script crashed halfway without a
transaction, the database would keep half the changes, for example rentals inserted but their
payments missing. That leaves the source in a state no real business would produce, and the
run summary would no longer match what is actually in the database. The summary is my ground
truth for checking the pipeline later, so it has to be exactly right. With one transaction,
any error rolls everything back, and a saved summary always describes changes that were
really committed. The psycopg connection block does this: it commits on success and rolls
back on any error.

**2. Which events would `WHERE last_update > X` find, and which would it miss?**
It finds everything that writes to a table with a last_update column:
- New rentals, new customers and the new address rows from moves: these are inserts, and
  last_update defaults to now() when a row is inserted.
- Returns, email changes, deactivations, moves (customer.address_id changes) and price
  changes: these are updates, and the last_updated trigger sets last_update on every update.

It misses two events:
- **Payments.** The payment table has no last_update column, so there is nothing to compare
  against. New payments have to be found another way: by payment_id, which only increases.
- **Deletes.** A deleted payment leaves no row behind, so no query on the table can find it.
  The pipeline keeps the payment and never learns it was voided. The --with-deletes option
  exists to demonstrate this gap.

It also misses intermediate versions: if a customer's email changed twice between two
extracts, only the latest value is seen.

**3. What is the --seed option for?**
It makes a run repeatable. The simulator makes random choices (which customers, which films,
which prices), and a seeded random-number generator always produces the same sequence of
choices. If a run produces a strange result, I can rerun it with the same seed to get the
same choices and debug it. If no seed is given, the script picks one and records it in the
run summary, so every run can be repeated. Two conditions make this work: every query that
feeds the random choices uses ORDER BY, so the input lists are always in the same order, and
the database must start in the same state, since the choices depend on what is available.

## Phase 2: extract and load

**1. Why is the upper bound taken from the database's clock and not your desktop's?**
The bounds are compared against last_update, and the database stamps last_update with its
own clock. If the bound came from my computer and its clock ran even two minutes fast, I
would save a bookmark two minutes in the future, and rows the database stamped during those
two minutes would never be extracted. Using the database's clock for the bounds means both
sides of the comparison come from one source of truth.

**2. Walk through a crash after the rename but before the watermark update.**
The completed rename means the data files for this run were written successfully. A crash
right after it means the bookmark was never updated, so it still holds the previous run's
time. On the next run, the program reads that old bookmark and extracts the same data again,
plus anything that changed since. Those rows end up in the landing zone twice: duplicates,
but nothing is lost, and Phase 3 removes the duplicates. This is why the bookmark is saved
last. If it were saved before the files and the program crashed in between, the next run
would start after rows that were never written, and they would be lost with no error.

**3. Why are landed files never modified or deleted?**
The landing zone works like a bronze layer: a raw, untouched record of everything extracted,
with cleanup done downstream. If something goes wrong in Phase 3 or later, I can rebuild from
the landing zone instead of re-extracting from the source. It is also history: every version
of a changed row lands as a new copy, so the files keep every price a film ever had, which
Phase 4 uses to build film history. I enforced this after a crash drill exposed a bug: two
runs started in the same second, got the same load ID, and the second silently overwrote the
first's files. I fixed it with microsecond load IDs and a guard that refuses to overwrite.

**4. Name two kinds of change this extraction cannot see.**
- **Deletes.** The extraction only asks for rows that are new or changed. A deleted row leaves
  nothing behind to find, so the warehouse keeps it. Phase 5 measures this with the
  simulator's --with-deletes option.
- **Changes between runs.** Edits are caught through last_update, but only the row's state at
  extraction time. If a customer's email changes twice between runs, only the second value is
  seen and the first is lost. History in the warehouse is only as detailed as the extract
  schedule.
Reading the database's change log (change data capture) would capture both, at the cost of
more infrastructure.

### Phase 2 checkpoint results
| Checkpoint | Result |
|---|---|
| First run | All 12 tables: rows extracted equal source row counts (rental 51,870; payment 51,125, total $171,135.75) |
| Nothing changed | Incremental tables 0 rows; payment 100 rows (the deliberate overlap); full tables copied whole |
| After changes (simulator seed 20) | customer 8, address 4, film 2, rental 35 (20 new + 15 returns), payment 120 (20 new + 100 overlap). Matches the simulator summary exactly |
| Crash drill (seed 30) | 52,000 landed rental rows; 51,950 distinct = 51,950 source rows. 35 exact duplicates (the crashed run's copy) and 15 changed versions (returns). No rows lost |

## Phase 3: dbt foundations

**1. What does ref() do that a hard-coded table name does not?**
ref() tells dbt that one model depends on another, so dbt builds them in the right order
automatically: if B refs A, A is built first. With a hard-coded name, dbt cannot see the
dependency and may build B before A exists. ref() also fills in the right table name for
the target, so the same model runs on DuckDB now and Snowflake later without edits.

**2. When is a view the right materialization, and when a table?**
A view stores nothing: it is a saved query that runs again every time it is read, so it is
always current but slower to query. A table stores the results: fast to read, but only as
current as the last build. Views suit light models that should always reflect the latest
data (staging). Tables suit models that are queried often or are expensive to compute
(the marts in Phase 4).

**3. The landing zone can hold the same row twice. Where is that handled, and why there?**
Duplicates are allowed in Phase 2 so the extract never loses data. They are removed in the
staging models, which keep one row per key with qualify row_number(), newest first. Staging
is the first layer that reads the landing zone, so cleaning once there means every model
built on top of it is clean, and the extract can stay simple.

**4. What is in target/compiled/, and when would you look at it?**
The plain SQL dbt actually runs, after it replaces source() and ref() with real table and
file names. I look there when a model fails, to see exactly what was run and find the error.

### Phase 3 checkpoint results
| Checkpoint | Result |
|---|---|
| dbt build | 12 staging models and 37 tests: PASS=49, ERROR=0 |
| Counts match the source | stg_rental 51,970 = 51,970 rentals in the source, from a landing zone holding duplicates and old versions |
| A change flows through | After simulator seed 40, an extract and a rebuild, customer 137's new email appears in stg_customer on exactly one row |

## Phase 4: star schema and history

**1. State the grain of each fact table.**
fct_rental: one row per rental. fct_payment: one row per payment.

**2. Why does dim_customer need a surrogate key when customer_id already exists?**
Because one customer can now have several rows, one per version (before and after a move,
an email change or a deactivation), so customer_id is no longer unique. customer_key
identifies one version, and a fact row points at the exact version that was valid when the
event happened.

**3. Why are validity periods half-open? What goes wrong with overlaps or gaps?**
Each version is valid from valid_from (included) up to valid_to (excluded), and each
version's valid_to equals the next version's valid_from. With >= on the start and < on the
end, an event at the exact moment of a change matches exactly one version. If versions
overlapped, an event could match two versions and be counted twice. If there were a gap, an
event could match none and disappear from the fact table. The first version is stretched
back to 1900 and the last runs to 9999, so every event finds a version.

**4. Why do the fact tables filter on when rows landed, not on rental_date?**
A rental changes after it is created: it is returned later. A returned rental keeps its old
rental_date, so a filter on rental_date would skip the return and the rental would stay open
in the warehouse. Filtering on _extracted_at picks up every row that arrived since the last
build, whatever its date, and unique_key replaces the existing row instead of adding a
second one. A one-day reach-back adds a safety margin; reprocessed rows are harmless.

**5. What does --full-refresh do, and when is it needed?**
It drops the incremental fact tables and rebuilds every row from scratch with the current
logic. Normal incremental runs leave old rows untouched, so after changing a model's logic
(for example, how is_late is calculated), old rows would keep the old result until a full
refresh. It is also the clean-rebuild option after a bad load. Snapshots are not affected,
so customer history survives it.

### Phase 4 checkpoint results
| Checkpoint | Result |
|---|---|
| dbt build | 97 of 97 passed: 23 models, 1 snapshot, 73 tests |
| Simple dimensions | dim_date 2,191 days; dim_store 500; dim_staff 1,500 (same as source) |
| History | After a simulator run, 6 customers had 2 versions (3 email changes, 2 moves, 1 deactivation). Films with price changes had 2 versions, including one changed three days before dim_film was first built |
| Facts | fct_rental 51,990 and fct_payment 51,245, matching the source exactly |
| Incremental | After simulator seed 60, open rentals were 293 in both the warehouse and the source: returns updated existing rows and new rentals were added |
| History changes the answer | Revenue by city "at the time" vs "today" differed for 7 cities. Fully explained by 4 customers who moved (e.g. customer 366: 79 payments, $266.21 moved from Balikesir to Mit Ghamr). Grand totals identical |
| Full refresh | 52,010 rentals and 51,265 payments, identical to the incremental result; 1,031 customer versions preserved |

## Phase 5: tests, reconciliation and CI

**1. What is the difference between a data test and a unit test? Which would have caught the
stock project's missing tickers?**
A data test checks the real data against a rule, such as unique keys, valid relationships or
no negative amounts. A unit test checks a model's logic on a few hand-written input rows with a
known expected output, such as whether is_late is correct for a rental out exactly the allowed
number of days. The missing tickers were a data problem, not a logic problem: the code was
right, but some days never arrived. A data test checking completeness (every ticker has a row
for every trading day) would have caught it. A unit test would not, because the logic worked
on the rows it was given.

**2. Why does CI run dbt build twice?**
The first build starts from nothing: the snapshot has no earlier version to compare against,
and the incremental fact tables are built in full. The logic that matters most (the snapshot
detecting a change, and incremental loading updating an existing row) only runs on a later
build. The CI fixture adds a second load with a customer move, a price change and a return,
then builds again, so those paths are tested on every push.

**3. Reconciliation passed yesterday and fails today. Three possible causes.**
- A row was deleted in the source. The extract cannot see deletes, so the warehouse holds one
  more row than the source reports (the known limit in ADR-004).
- A recent change to a model's logic drops or duplicates rows, for example a join that no
  longer matches every row.
- An extract ran partly or failed: data files landed without an audit record, or the
  source changed between the extract's data read and its row count.
Each one shows up differently: a delete makes the warehouse larger than the source; a dropped
join makes it smaller.

**4. If the source deletes a row, what does the warehouse do now, and how would someone
find out?**
The warehouse keeps the row, because extraction only asks for new or changed rows. For
payments, recon_payments_deleted_in_source warns on every build with the number of payments
and the amount deleted in the source (measured: 1 payment, $4.99). For other tables,
recon_row_counts fails the build because the counts no longer match. The real fixes are
listed in ADR-004: soft deletes in the source app, change data capture, or a key comparison.

### Phase 5 checkpoint results
| Checkpoint | Result |
|---|---|
| Tests | 90 data tests (including 5 data-quality warnings and 3 reconciliation checks), 2 unit tests, and 1 CI-only known-answers test |
| Data-quality warnings | Match the source profile: 14,665 payments before their rental; 750 rentals without payment; 43 contradicting active flags; 116 capped return dates; 1 city over 10% of customers |
| Delete blind spot | One deleted payment: source 51,264 payments / $171,567.36, warehouse 51,265 / $171,572.35. Caught by reconciliation; handled as a warning (ADR-004) |
| CI | Green on main. Runs pytest, then dbt build twice on a hand-designed fixture, in about 50 seconds |
| CI catches a bug | Changing the late flag from > to >= on a branch turned CI red in 45 seconds; the is_late_flag unit test failed and fct_rental was not built |

## Phase 6: orchestration and operations

**1. Why is max_active_runs=1 necessary here? Two reasons specific to this pipeline.**
- Watermarks: two runs at once would read the same saved watermark, extract overlapping
  windows, and each save its own new watermark. The last one to save wins, which can move the
  bookmark past rows the other run never finished.
- DuckDB allows one writer at a time. Two dbt builds against rental_dw.duckdb would collide on
  the file lock, and the snapshot could record changes out of order.

**2. A task failed and Airflow retried it. Why did the retry not create duplicate facts?**
Through each layer: the watermark is saved only after a successful extract, so the retry
re-reads the same window. The re-landed rows are duplicates in the landing zone, which is
allowed. Staging keeps one row per key (newest first). The fact tables use unique_key, so a
re-processed row replaces its existing row. Measured in drill 2A: 270 duplicate rows in landing,
0 duplicate facts.

**3. A new column appears in a source table. What does the pipeline do today, and what would
you want at a company?**
Today it is ignored silently: config.py lists columns explicitly, so the new column is never
extracted. That protects the warehouse from breaking, but nobody is told. At a company I would
want schema drift detection: an alert when the source's columns differ from the configured
list, so a person decides whether to add the column.

**4. What is the difference between a pipeline that failed and one that succeeded with wrong
data? Which is worse, and what defends against each?**
A failed pipeline is visible: tasks go red, alerts fire, and the data is stale but correct. A
pipeline that succeeds with wrong data looks healthy while people make decisions on bad
numbers, so it is worse. Failures are handled with retries, alerts and a runbook. Wrong data is
defended against with data tests, reconciliation against the source, and alerting on
warnings, because drill 3 showed a warning inside a green task goes unseen.

### Phase 6 checkpoint results
| Checkpoint | Result |
|---|---|
| DAG runs end to end | extract_load, dbt_build and reconcile green; after a simulator run, fct_rental 52,030 = source |
| Real incident | First container run failed on time-zone-dependent surrogate keys; fixed by pinning DuckDB to UTC |
| Drill 1 | Added column ignored silently; renamed column failed the extract immediately |
| Drill 2 | Crash and retry: 0 duplicate facts (270 duplicates in landing). Bad row: reached fct_payment before its test failed |
| Drill 3 | One delete: DAG all green, only a warning in the reconcile log |

## Phase 7: Snowflake

### Portability fixes
| Issue | Cause | Fix |
|---|---|---|
| None in the dbt models: first Snowflake build passed (PASS=109 WARN=5 ERROR=0, same as DuckDB) | Models already used dbt.dateadd/dbt.datediff, a dispatched to_utc_date macro, and plain casts | None needed |
| Snowflake cannot read Parquet files on my laptop | DuckDB reads files in place; Snowflake is in the cloud | Loader: PUT to an internal stage, then COPY INTO raw tables |
| Session time zone defaults to America/Los_Angeles | Snowflake account default | `alter user pipeline_user set timezone = 'UTC'` (same lesson as the Phase 6 incident) |
| Parquet timestamps need the right file format setting | Snowflake reads Parquet logical types only when asked | `use_logical_type = true` on the file format |

**1. What is a virtual warehouse, and why can storage and compute be billed separately?**
A virtual warehouse is the compute: the machines that run queries. The data sits in cloud
storage, separate from any warehouse. Since they're separate, compute can be switched off
while the data stays put, so storage is paid all the time and compute only while queries run.
Several warehouses can also read the same data at once.

**2. Why is XSMALL with auto-suspend the right choice here? When would a larger warehouse
be cheaper overall?**
The data is small, so XSMALL finishes a full build in about 18 seconds, and auto-suspend means
it costs nothing between runs. Each size up doubles the credits per hour, but if a big job runs
more than twice as fast on the bigger size, total credits go down. That happens with large
scans and joins that split well across more machines.

**3. How does COPY INTO avoid loading the same file twice? How does that compare with your
own watermark file?**
COPY INTO keeps a load history per table for 64 days and skips files it has already loaded.
Running the loader twice loaded 0 files the second time. My watermark tracks one timestamp per
table, works on rows in the source, and never expires. COPY's history works on files in the
landing zone. Both make reruns safe at their own step.

**4. Which of your portability fixes surprised you, and what does it tell you about
"standard" SQL?**
That there weren't any in the models. Using dbt's cross-database macros from the start meant
the SQL ran unchanged. The differences were all around the edges: loading files, the session
time zone, file format settings. "Standard" SQL covers the queries pretty well; it's the setup
and the data movement where engines really differ.

### Phase 7 results
| Measurement | Result |
|---|---|
| First Snowflake build | PASS=109 WARN=5 ERROR=0, identical to DuckDB, 17.5 s |
| Facts on both engines | 52,050 rentals and 51,305 payments on both |
| Two cycles on Snowflake | Both green; fct_rental 52,090 = source; snapshot added 8 versions each cycle |
| Loader idempotency | Second run: 0 files, 0 rows loaded |
| fct_rental full rebuild vs incremental | 1.61 s vs 2.62 s |
| fct_payment full rebuild vs incremental | 1.39 s vs 2.08 s |
| Data scanned, fct_rental | 2.10 MB full rebuild vs 5.12 MB incremental (MERGE) |
| Credits per daily run | about 0.03 (calculated: ~20 s of work, billed as 60 s minimum + 60 s idle before auto-suspend) |
| Auto-suspend savings | about 24 credits/day vs leaving XSMALL on |
| Zero-copy clone | full copy of the database in 25 s, count matched (52,090) |
| Time Travel | queried raw.country as it was 10 minutes earlier, and restored a bad update from it |

**Why incremental was slower here:** a full rebuild is one CREATE TABLE AS SELECT. An
incremental run is a MERGE, which reads the new rows (through the same staging views, which
still scan all of raw) plus the existing fact table, with fixed overhead per statement. At 52K
rows that overhead dominates. Incremental pays off at scale, and only if the new-row query
actually skips old data (for example, filtering raw by load date before staging).