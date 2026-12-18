"""Which tables to extract, which columns, and how to find their new rows."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TableConfig:
    name: str                  # source table name
    key: tuple                 # primary key column(s): the row's business identity
    columns: tuple             # exact columns to extract, in order
    strategy: str              # "incremental", "append" or "full"
    cursor_column: str = None  # column that tracks progress (None for "full")


TABLES = [
    # ---- Changing tables: extract rows whose last_update moved past the watermark ----
    TableConfig(
        name="customer",
        key=("customer_id",),
        columns=("customer_id", "store_id", "first_name", "last_name", "email",
                 "address_id", "activebool", "create_date", "last_update", "active"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="address",
        key=("address_id",),
        columns=("address_id", "address", "address2", "district", "city_id",
                 "postal_code", "phone", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="film",
        key=("film_id",),
        columns=("film_id", "title", "description", "release_year", "language_id",
                 "original_language_id", "rental_duration", "rental_rate", "length",
                 "replacement_cost", "rating", "special_features", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="inventory",
        key=("inventory_id",),
        columns=("inventory_id", "film_id", "store_id", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="rental",
        key=("rental_id",),
        columns=("rental_id", "rental_date", "inventory_id", "customer_id",
                 "return_date", "staff_id", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="staff",
        key=("staff_id",),
        columns=("staff_id", "first_name", "last_name", "address_id", "email",
                 "store_id", "active", "username", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),
    TableConfig(
        name="store",
        key=("store_id",),
        columns=("store_id", "manager_staff_id", "address_id", "last_update"),
        strategy="incremental",
        cursor_column="last_update",
    ),

    # ---- Insert-only: no last_update, so track the highest payment_id instead ----
    TableConfig(
        name="payment",
        key=("payment_id",),
        columns=("payment_id", "customer_id", "staff_id", "rental_id", "amount",
                 "payment_date"),
        strategy="append",
        cursor_column="payment_id",
    ),

    # ---- Small reference tables: copy the whole table every run ----
    TableConfig(
        name="category",
        key=("category_id",),
        columns=("category_id", "name", "last_update"),
        strategy="full",
    ),
    TableConfig(
        name="film_category",
        key=("film_id", "category_id"),
        columns=("film_id", "category_id", "last_update"),
        strategy="full",
    ),
    TableConfig(
        name="city",
        key=("city_id",),
        columns=("city_id", "city", "country_id", "last_update"),
        strategy="full",
    ),
    TableConfig(
        name="country",
        key=("country_id",),
        columns=("country_id", "country", "last_update"),
        strategy="full",
    ),
]