"""Write a tiny, hand-designed landing zone for CI, where every right answer is known.

Usage (from anywhere):
    python scripts/make_ci_fixture.py --step 1   # first load
    python scripts/make_ci_fixture.py --step 2   # second load: a move, a price change,
                                                 # a return and two new rentals

Files go to warehouse/ci_landing/, in the same layout extract_load writes.
"""
import argparse
import shutil
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

LANDING = Path(__file__).resolve().parents[1] / "warehouse" / "ci_landing"

LOAD_1 = "20260112T000000000000Z"
LOAD_2 = "20260120T000000000000Z"


def ts(day, hour=0):
    """A UTC timestamp in January 2026."""
    return datetime(2026, 1, day, hour, tzinfo=timezone.utc)


AUDIT_SCHEMA = pa.schema([
    ("load_id", pa.string()),
    ("table_name", pa.string()),
    ("strategy", pa.string()),
    ("watermark_from", pa.string()),
    ("watermark_to", pa.string()),
    ("rows_extracted", pa.int64()),
    ("source_row_count", pa.int64()),
    ("source_amount_total", pa.decimal128(12, 2)),
    ("extracted_at", pa.timestamp("us", tz="UTC")),
])


def write(table, load_id, extracted_at, rows):
    """Write one table's rows for one load, with the two lineage columns."""
    columns = {name: [row[name] for row in rows] for name in rows[0]}
    columns["_load_id"] = [load_id] * len(rows)
    columns["_extracted_at"] = [extracted_at] * len(rows)
    folder = LANDING / table / f"load_id={load_id}"
    folder.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.table(columns), folder / f"{table}.parquet")


def write_audit(load_id, extracted_at, source_counts, payment_total):
    records = [
        {
            "load_id": load_id,
            "table_name": table,
            "strategy": "fixture",
            "watermark_from": None,
            "watermark_to": None,
            "rows_extracted": 0,
            "source_row_count": count,
            "source_amount_total": payment_total if table == "payment" else None,
            "extracted_at": extracted_at,
        }
        for table, count in source_counts.items()
    ]
    folder = LANDING / "_audit" / f"load_id={load_id}"
    folder.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(records, schema=AUDIT_SCHEMA), folder / "audit.parquet")


# ---------- Reference tables: copied in full on every load ----------

COUNTRIES = [
    {"country_id": 1, "country": "Canada", "last_update": ts(1)},
    {"country_id": 2, "country": "Peru", "last_update": ts(1)},
]
CITIES = [
    {"city_id": 1, "city": "Toronto", "country_id": 1, "last_update": ts(1)},
    {"city_id": 2, "city": "Lima", "country_id": 2, "last_update": ts(1)},
    {"city_id": 3, "city": "Ottawa", "country_id": 1, "last_update": ts(1)},
]
CATEGORIES = [
    {"category_id": 1, "name": "Action", "last_update": ts(1)},
    {"category_id": 2, "name": "Comedy", "last_update": ts(1)},
]
FILM_CATEGORIES = [  # film 3 is in two categories, to exercise the bridge weights
    {"film_id": 1, "category_id": 1, "last_update": ts(1)},
    {"film_id": 2, "category_id": 2, "last_update": ts(1)},
    {"film_id": 3, "category_id": 1, "last_update": ts(1)},
    {"film_id": 3, "category_id": 2, "last_update": ts(1)},
]


def address(address_id, city_id, day):
    return {"address_id": address_id, "address": f"{address_id} Fixture St", "address2": None,
            "district": "Fixture", "city_id": city_id, "postal_code": "00000",
            "phone": "5550000000", "last_update": ts(day)}


def customer(customer_id, address_id, day):
    return {"customer_id": customer_id, "store_id": 1, "first_name": f"First{customer_id}",
            "last_name": f"Last{customer_id}", "email": f"c{customer_id}@example.com",
            "address_id": address_id, "activebool": True,
            "create_date": datetime(2025, 12, 1).date(), "last_update": ts(day), "active": 1}


def film(film_id, rate, duration, day):
    return {"film_id": film_id, "title": f"FILM {film_id}", "description": "Fixture film",
            "release_year": 2006, "language_id": 1, "original_language_id": None,
            "rental_duration": duration, "rental_rate": Decimal(rate), "length": 90,
            "replacement_cost": Decimal("19.99"), "rating": "PG",
            "special_features": ["Trailers"], "last_update": ts(day)}


def rental(rental_id, rented_day, inventory_id, customer_id, returned_day, updated_day):
    return {"rental_id": rental_id, "rental_date": ts(rented_day), "inventory_id": inventory_id,
            "customer_id": customer_id,
            "return_date": ts(returned_day) if returned_day else None,
            "staff_id": 1, "last_update": ts(updated_day)}


def payment(payment_id, customer_id, rental_id, amount, day):
    return {"payment_id": payment_id, "customer_id": customer_id, "staff_id": 1,
            "rental_id": rental_id, "amount": Decimal(amount), "payment_date": ts(day)}


def step_1():
    """First load: 3 customers, 3 films, 5 rentals and their payments."""
    at = ts(12)
    write("country", LOAD_1, at, COUNTRIES)
    write("city", LOAD_1, at, CITIES)
    write("category", LOAD_1, at, CATEGORIES)
    write("film_category", LOAD_1, at, FILM_CATEGORIES)
    write("address", LOAD_1, at, [address(1, 1, 1), address(2, 3, 1), address(3, 2, 1),
                                  address(4, 1, 1), address(5, 1, 1)])
    write("store", LOAD_1, at, [{"store_id": 1, "manager_staff_id": 1, "address_id": 4,
                                 "last_update": ts(1)}])
    write("staff", LOAD_1, at, [{"staff_id": 1, "first_name": "Sam", "last_name": "Clerk",
                                 "address_id": 5, "email": "sam@example.com", "store_id": 1,
                                 "active": True, "username": "sam", "last_update": ts(1)}])
    write("customer", LOAD_1, at, [customer(1, 1, 1), customer(2, 2, 1), customer(3, 3, 1)])
    write("film", LOAD_1, at, [film(1, "0.99", 3, 1), film(2, "2.99", 5, 1),
                               film(3, "4.99", 7, 1)])
    write("inventory", LOAD_1, at, [
        {"inventory_id": i, "film_id": f, "store_id": 1, "last_update": ts(1)}
        for i, f in [(1, 1), (2, 2), (3, 3), (4, 1), (5, 2)]
    ])
    write("rental", LOAD_1, at, [
        rental(1, 2, 1, 1, 4, 4),        # 2 days, allowed 3: on time
        rental(2, 3, 2, 2, 10, 10),      # 7 days, allowed 5: late
        rental(3, 5, 3, 3, None, 5),     # still out
        rental(4, 6, 4, 1, None, 6),     # still out
        rental(5, 7, 5, 2, 9, 9),        # 2 days, allowed 5: on time
    ])
    write("payment", LOAD_1, at, [
        payment(1, 1, 1, "0.99", 2), payment(2, 2, 2, "2.99", 3), payment(3, 3, 3, "4.99", 5),
        payment(4, 1, 4, "0.99", 6), payment(5, 2, 5, "2.99", 7),
    ])
    write_audit(LOAD_1, at, {
        "customer": 3, "address": 5, "city": 3, "country": 2, "film": 3, "category": 2,
        "film_category": 4, "inventory": 5, "rental": 5, "payment": 5, "staff": 1, "store": 1,
    }, Decimal("12.95"))


def step_2():
    """Second load: customer 1 moves to Lima, film 1 goes from 0.99 to 2.99,
    rental 3 is returned late, and rentals 6 and 7 are new."""
    at = ts(20)
    write("country", LOAD_2, at, COUNTRIES)
    write("city", LOAD_2, at, CITIES)
    write("category", LOAD_2, at, CATEGORIES)
    write("film_category", LOAD_2, at, FILM_CATEGORIES)
    write("address", LOAD_2, at, [address(6, 2, 15)])
    write("customer", LOAD_2, at, [customer(1, 6, 15)])
    write("film", LOAD_2, at, [film(1, "2.99", 3, 15)])
    write("rental", LOAD_2, at, [
        rental(3, 5, 3, 3, 16, 16),      # returned after 11 days, allowed 7: late
        rental(6, 17, 1, 3, None, 17),   # new, film 1 at its new price
        rental(7, 18, 2, 2, None, 18),   # new
    ])
    write("payment", LOAD_2, at, [payment(6, 3, 6, "2.99", 17), payment(7, 2, 7, "2.99", 18)])
    write_audit(LOAD_2, at, {
        "customer": 3, "address": 6, "city": 3, "country": 2, "film": 3, "category": 2,
        "film_category": 4, "inventory": 5, "rental": 7, "payment": 7, "staff": 1, "store": 1,
    }, Decimal("18.93"))


def main():
    parser = argparse.ArgumentParser(description="Write the CI landing-zone fixture.")
    parser.add_argument("--step", type=int, choices=[1, 2], required=True)
    args = parser.parse_args()
    if args.step == 1:
        shutil.rmtree(LANDING, ignore_errors=True)  # always start CI from a clean fixture
        step_1()
    else:
        step_2()
    print(f"CI fixture step {args.step} written to {LANDING}")


if __name__ == "__main__":
    main()