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