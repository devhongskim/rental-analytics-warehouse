import random
from decimal import Decimal

from simulator.simulate import (
    RENTAL_RATES,
    new_rental_rate,
    plan_customer_changes,
    plan_rentals,
)

CUSTOMERS = [1, 2, 3]
ITEMS = [  # (inventory_id, store_id, rental_rate)
    (10, 1, Decimal("0.99")),
    (11, 1, Decimal("2.99")),
    (12, 2, Decimal("4.99")),
    (13, 3, Decimal("0.99")),  # store 3 has no staff
]
STAFF_BY_STORE = {1: [100, 101], 2: [200]}


def test_plan_rentals_never_rents_the_same_copy_twice():
    plans = plan_rentals(random.Random(0), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=3)
    inventory_ids = [p["inventory_id"] for p in plans]
    assert len(inventory_ids) == len(set(inventory_ids))


def test_plan_rentals_uses_staff_from_the_copys_store():
    store_of = {item[0]: item[1] for item in ITEMS}
    plans = plan_rentals(random.Random(0), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=3)
    for p in plans:
        assert p["staff_id"] in STAFF_BY_STORE[store_of[p["inventory_id"]]]


def test_plan_rentals_skips_stores_with_no_staff():
    plans = plan_rentals(random.Random(0), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=10)
    assert 13 not in [p["inventory_id"] for p in plans]
    assert len(plans) == 3  # only 3 copies are rentable


def test_plan_rentals_charges_the_films_rate():
    rate_of = {item[0]: item[2] for item in ITEMS}
    plans = plan_rentals(random.Random(0), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=3)
    for p in plans:
        assert p["amount"] == rate_of[p["inventory_id"]]


def test_same_seed_gives_same_plan():
    first = plan_rentals(random.Random(42), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=3)
    second = plan_rentals(random.Random(42), CUSTOMERS, ITEMS, STAFF_BY_STORE, n=3)
    assert first == second


def test_customer_change_groups_do_not_overlap():
    customers = [(i, "First", "Last") for i in range(10)]
    groups = plan_customer_changes(random.Random(0), customers, 3, 2, 1)
    ids = [c[0] for group in groups.values() for c in group]
    assert len(ids) == len(set(ids)) == 6
    assert (len(groups["email"]), len(groups["move"]), len(groups["deactivate"])) == (3, 2, 1)


def test_new_rental_rate_always_changes_the_price():
    rng = random.Random(0)
    for current in RENTAL_RATES:
        for _ in range(20):
            assert new_rental_rate(rng, current) != current