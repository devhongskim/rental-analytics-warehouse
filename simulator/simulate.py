"""Simulate a burst of business activity in the Pagila source database.

One run is one transaction: either every change is committed, or none is.
"""
import argparse
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RUNS_DIR = Path(__file__).parent / "runs"


def parse_args():
    parser = argparse.ArgumentParser(description="Generate business activity in Pagila.")
    parser.add_argument("--rentals", type=int, default=20, help="new rentals, each with a payment")
    parser.add_argument("--returns", type=int, default=15, help="open rentals to return")
    parser.add_argument("--email-changes", type=int, default=3)
    parser.add_argument("--moves", type=int, default=2, help="customers who move to a new address")
    parser.add_argument("--deactivations", type=int, default=1)
    parser.add_argument("--price-changes", type=int, default=2)
    parser.add_argument("--new-customers", type=int, default=2)
    parser.add_argument("--with-deletes", action="store_true", help="also void (delete) one payment")
    parser.add_argument("--seed", type=int, default=None, help="random seed for a repeatable run")
    return parser.parse_args()


def connect():
    load_dotenv()
    return psycopg.connect(
        host=os.environ["SOURCE_DB_HOST"],
        port=os.environ["SOURCE_DB_PORT"],
        dbname=os.environ["SOURCE_DB_NAME"],
        user=os.environ["SOURCE_DB_USER"],
        password=os.environ["SOURCE_DB_PASSWORD"],
        connect_timeout=10,
    )


def save_summary(summary):
    RUNS_DIR.mkdir(exist_ok=True)
    stamp = summary["started_at"].replace(":", "").replace("-", "")[:15]
    path = RUNS_DIR / f"run_{stamp}.json"
    path.write_text(json.dumps(summary, indent=2))
    return path

# ---------- New rentals ----------

def fetch_rental_candidates(cur):
    """Read what the simulator may choose from. ORDER BY makes the seed repeatable."""
    cur.execute("""
        SELECT customer_id
        FROM customer
        WHERE activebool AND active = 1
        ORDER BY customer_id
    """)
    customers = [row[0] for row in cur.fetchall()]

    cur.execute("""
        SELECT i.inventory_id, i.store_id, f.rental_rate
        FROM inventory i
        JOIN film f ON f.film_id = i.film_id
        WHERE NOT EXISTS (
            SELECT 1 FROM rental r
            WHERE r.inventory_id = i.inventory_id
              AND r.return_date IS NULL
        )
        ORDER BY i.inventory_id
    """)
    items = cur.fetchall()  # list of (inventory_id, store_id, rental_rate)

    cur.execute("""
        SELECT store_id, staff_id
        FROM staff
        WHERE active
        ORDER BY store_id, staff_id
    """)
    staff_by_store = {}
    for store_id, staff_id in cur.fetchall():
        staff_by_store.setdefault(store_id, []).append(staff_id)

    return customers, items, staff_by_store


def plan_rentals(rng, customers, items, staff_by_store, n):
    """Pure function: decide who rents what, from whom. No database access."""
    rentable = [item for item in items if item[1] in staff_by_store]
    chosen_items = rng.sample(rentable, min(n, len(rentable)))

    plans = []
    for inventory_id, store_id, rental_rate in chosen_items:
        plans.append({
            "customer_id": rng.choice(customers),
            "inventory_id": inventory_id,
            "staff_id": rng.choice(staff_by_store[store_id]),
            "amount": rental_rate,
        })
    return plans


def apply_rentals(cur, plans):
    """Insert each planned rental and its payment."""
    for p in plans:
        cur.execute(
            """
            INSERT INTO rental (rental_date, inventory_id, customer_id, staff_id)
            VALUES (now(), %s, %s, %s)
            RETURNING rental_id
            """,
            (p["inventory_id"], p["customer_id"], p["staff_id"]),
        )
        (rental_id,) = cur.fetchone()

        cur.execute(
            """
            INSERT INTO payment (customer_id, staff_id, rental_id, amount, payment_date)
            VALUES (%s, %s, %s, %s, now())
            """,
            (p["customer_id"], p["staff_id"], rental_id, p["amount"]),
        )
    return len(plans)


# ---------- Returns ----------

def fetch_open_rentals(cur):
    """Open rentals from the past year, excluding any created in this run."""
    cur.execute("""
        SELECT rental_id
        FROM rental
        WHERE return_date IS NULL
          AND rental_date < now()
          AND rental_date > now() - INTERVAL '1 year'
        ORDER BY rental_id
    """)
    return [row[0] for row in cur.fetchall()]


def plan_returns(rng, open_rentals, n):
    """Pure function: choose which open rentals come back."""
    return rng.sample(open_rentals, min(n, len(open_rentals)))


def apply_returns(cur, rental_ids):
    """Mark the chosen rentals as returned now. Returns how many rows changed."""
    returned = 0
    for rental_id in rental_ids:
        cur.execute(
            """
            UPDATE rental
            SET return_date = now()
            WHERE rental_id = %s
              AND return_date IS NULL
            """,
            (rental_id,),
        )
        returned += cur.rowcount
    return returned


# ---------- Customer changes ----------

STREETS = ["Maple Ave", "Oak St", "Pine Rd", "Cedar Ln", "Elm St", "Birch Way", "Lake Dr", "Hill Rd"]


def fetch_active_customers(cur):
    cur.execute("""
        SELECT customer_id, first_name, last_name
        FROM customer
        WHERE activebool AND active = 1
        ORDER BY customer_id
    """)
    return cur.fetchall()  # list of (customer_id, first_name, last_name)


def fetch_city_ids(cur):
    cur.execute("SELECT city_id FROM city ORDER BY city_id")
    return [row[0] for row in cur.fetchall()]


def plan_customer_changes(rng, customers, n_email, n_move, n_deactivate):
    """Pure function: pick distinct customers and split them among the three events."""
    total = min(n_email + n_move + n_deactivate, len(customers))
    chosen = rng.sample(customers, total)
    return {
        "email": chosen[:n_email],
        "move": chosen[n_email:n_email + n_move],
        "deactivate": chosen[n_email + n_move:total],
    }


def make_email(rng, first_name, last_name):
    """Pure function: a new, plausible email address."""
    return f"{first_name}.{last_name}.{rng.randint(100, 999)}@example.com".lower()


def make_address(rng, city_ids):
    """Pure function: a new address in a random city."""
    return {
        "address": f"{rng.randint(1, 9999)} {rng.choice(STREETS)}",
        "district": "Simulated",
        "city_id": rng.choice(city_ids),
        "postal_code": f"{rng.randint(10000, 99999)}",
        "phone": f"{rng.randint(2000000000, 9999999999)}",
    }


def apply_email_changes(cur, rng, customers):
    changed = 0
    for customer_id, first_name, last_name in customers:
        cur.execute(
            "UPDATE customer SET email = %s WHERE customer_id = %s",
            (make_email(rng, first_name, last_name), customer_id),
        )
        changed += cur.rowcount
    return changed


def apply_moves(cur, rng, customers, city_ids):
    moved = 0
    for customer_id, _first, _last in customers:
        a = make_address(rng, city_ids)
        cur.execute(
            """
            INSERT INTO address (address, district, city_id, postal_code, phone)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING address_id
            """,
            (a["address"], a["district"], a["city_id"], a["postal_code"], a["phone"]),
        )
        (address_id,) = cur.fetchone()
        cur.execute(
            "UPDATE customer SET address_id = %s WHERE customer_id = %s",
            (address_id, customer_id),
        )
        moved += cur.rowcount
    return moved


def apply_deactivations(cur, customers):
    deactivated = 0
    for customer_id, _first, _last in customers:
        cur.execute(
            """
            UPDATE customer
            SET activebool = false, active = 0
            WHERE customer_id = %s AND activebool
            """,
            (customer_id,),
        )
        deactivated += cur.rowcount
    return deactivated


# ---------- Price changes ----------

from decimal import Decimal

RENTAL_RATES = [Decimal("0.99"), Decimal("2.99"), Decimal("4.99")]


def fetch_films(cur):
    cur.execute("SELECT film_id, rental_rate FROM film ORDER BY film_id")
    return cur.fetchall()  # list of (film_id, rental_rate)


def new_rental_rate(rng, current_rate):
    """Pure function: pick a standard rate different from the current one."""
    options = [rate for rate in RENTAL_RATES if rate != current_rate]
    return rng.choice(options)


def apply_price_changes(cur, rng, films, n):
    changed = 0
    for film_id, current_rate in rng.sample(films, min(n, len(films))):
        cur.execute(
            "UPDATE film SET rental_rate = %s WHERE film_id = %s",
            (new_rental_rate(rng, current_rate), film_id),
        )
        changed += cur.rowcount
    return changed


# ---------- New customers ----------

FIRST_NAMES = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Jamie", "Avery"]
LAST_NAMES = ["Rivera", "Chen", "Patel", "Okafor", "Novak", "Kim", "Silva", "Larsen"]


def fetch_store_ids(cur):
    cur.execute("SELECT store_id FROM store ORDER BY store_id")
    return [row[0] for row in cur.fetchall()]


def apply_new_customers(cur, rng, n, store_ids, city_ids):
    created = 0
    for _ in range(n):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        a = make_address(rng, city_ids)
        cur.execute(
            """
            INSERT INTO address (address, district, city_id, postal_code, phone)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING address_id
            """,
            (a["address"], a["district"], a["city_id"], a["postal_code"], a["phone"]),
        )
        (address_id,) = cur.fetchone()
        cur.execute(
            """
            INSERT INTO customer (store_id, first_name, last_name, email, address_id, activebool, active)
            VALUES (%s, %s, %s, %s, %s, true, 1)
            """,
            (rng.choice(store_ids), first, last, make_email(rng, first, last), address_id),
        )
        created += cur.rowcount
    return created


# ---------- Deletes ----------

def fetch_payment_ids(cur):
    cur.execute("SELECT payment_id FROM payment ORDER BY payment_id")
    return [row[0] for row in cur.fetchall()]


def apply_payment_delete(cur, rng, payment_ids):
    """Delete one payment, as if voided. Returns the deleted IDs."""
    payment_id = rng.choice(payment_ids)
    cur.execute("DELETE FROM payment WHERE payment_id = %s", (payment_id,))
    return [payment_id] if cur.rowcount else []


def main():
    args = parse_args()
    seed = args.seed if args.seed is not None else random.randrange(1_000_000)
    rng = random.Random(seed)

    summary = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "events": {
            "new_rentals": 0,
            "payments": 0,
            "returns": 0,
            "email_changes": 0,
            "moves": 0,
            "deactivations": 0,
            "price_changes": 0,
            "new_customers": 0,
            "deleted_payments": 0,
        },
    }

    with connect() as conn:
        with conn.cursor() as cur:
            if args.returns:
                open_rentals = fetch_open_rentals(cur)
                to_return = plan_returns(rng, open_rentals, args.returns)
                summary["events"]["returns"] = apply_returns(cur, to_return)

            if args.email_changes or args.moves or args.deactivations:
                customers = fetch_active_customers(cur)
                city_ids = fetch_city_ids(cur)
                groups = plan_customer_changes(
                rng, customers, args.email_changes, args.moves, args.deactivations
                )
                summary["events"]["email_changes"] = apply_email_changes(cur, rng, groups["email"])
                summary["events"]["moves"] = apply_moves(cur, rng, groups["move"], city_ids)
                summary["events"]["deactivations"] = apply_deactivations(cur, groups["deactivate"])    

            if args.price_changes:
                films = fetch_films(cur)
                summary["events"]["price_changes"] = apply_price_changes(
                    cur, rng, films, args.price_changes
                )

            if args.new_customers:
                store_ids = fetch_store_ids(cur)
                city_ids = fetch_city_ids(cur)
                summary["events"]["new_customers"] = apply_new_customers(
                    cur, rng, args.new_customers, store_ids, city_ids
                )

            if args.rentals:
                customers, items, staff_by_store = fetch_rental_candidates(cur)
                plans = plan_rentals(rng, customers, items, staff_by_store, args.rentals)
                count = apply_rentals(cur, plans)
                summary["events"]["new_rentals"] = count
                summary["events"]["payments"] = count

            if args.with_deletes:
                deleted = apply_payment_delete(cur, rng, fetch_payment_ids(cur))
                summary["events"]["deleted_payments"] = len(deleted)
                summary["deleted_payment_ids"] = deleted                

    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(summary, indent=2))
    path = save_summary(summary)
    print(f"Saved to {path}")


if __name__ == "__main__":
    main()