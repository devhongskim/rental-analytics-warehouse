"""Debugging tool: extract one table, ignoring watermarks, and write it to landing/."""
import sys
from datetime import datetime, timezone

from extract_load.config import TABLES
from extract_load.db import connect
from extract_load.extract import (
    build_query,
    fetch_rows,
    get_upper_bounds,
    rows_to_table,
    write_parquet,
)


def main(table_name):
    table = next(t for t in TABLES if t.name == table_name)
    load_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    with connect() as conn, conn.cursor() as cur:
        upper = get_upper_bounds(cur).get(table.strategy)
        sql, params = build_query(table, None, upper)
        print(sql)
        rows = fetch_rows(cur, sql, params)

    arrow_table = rows_to_table(table, rows, load_id, datetime.now(timezone.utc))
    path = write_parquet(arrow_table, "landing", table.name, load_id)
    print(f"{len(rows)} rows written to {path}")


if __name__ == "__main__":
    main(sys.argv[1])