"""Run one extract: every configured table, with watermarks and an audit record.

Usage: python -m extract_load.run [--fail-after-write]
"""
import argparse
import sys
from datetime import datetime, timezone

from extract_load.config import TABLES
from extract_load.db import connect
from extract_load.extract import (
    build_query,
    fetch_rows,
    get_source_stats,
    get_upper_bounds,
    read_watermarks,
    rows_to_table,
    save_watermarks,
    window_start,
    write_audit,
    write_parquet,
)

LANDING_DIR = "landing"
STATE_PATH = "landing/_state/watermarks.json"


def parse_args():
    parser = argparse.ArgumentParser(description="Extract changed rows from the source into landing/.")
    parser.add_argument(
        "--fail-after-write",
        action="store_true",
        help="exit after writing data files, before the audit and watermarks (crash drill)",
    )
    return parser.parse_args()


def new_watermark(table, saved, upper):
    """Pure function: the watermark to save after a successful run."""
    if table.strategy == "full":
        return None
    if table.strategy == "incremental":
        return upper.isoformat()
    if table.strategy == "append":
        if upper is None:
            return saved
        return upper if saved is None else max(int(saved), upper)
    raise ValueError(f"Unknown strategy: {table.strategy}")


def main():
    args = parse_args()
    load_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    watermarks = read_watermarks(STATE_PATH)
    updated = dict(watermarks)
    audit = []

    with connect() as conn, conn.cursor() as cur:
        bounds = get_upper_bounds(cur)

        for table in TABLES:
            saved = watermarks.get(table.name)
            start = window_start(table, saved)
            upper = bounds.get(table.strategy)

            sql, params = build_query(table, start, upper)
            rows = fetch_rows(cur, sql, params)
            extracted_at = datetime.now(timezone.utc)

            if rows:  # an empty extract writes no data file, but is still audited
                arrow_table = rows_to_table(table, rows, load_id, extracted_at)
                write_parquet(arrow_table, LANDING_DIR, table.name, load_id)

            source_rows, source_amount = get_source_stats(cur, table)
            audit.append({
                "load_id": load_id,
                "table_name": table.name,
                "strategy": table.strategy,
                "watermark_from": None if start is None else str(start),
                "watermark_to": None if upper is None else str(upper),
                "rows_extracted": len(rows),
                "source_row_count": source_rows,
                "source_amount_total": source_amount,
                "extracted_at": extracted_at,
            })
            updated[table.name] = new_watermark(table, saved, upper)
            print(f"{table.name:<14} {table.strategy:<12} {len(rows):>8,} rows")

    if args.fail_after_write:
        print("Simulated crash: data files written; audit and watermarks NOT saved.")
        sys.exit(1)

    write_audit(audit, LANDING_DIR, load_id)
    save_watermarks(STATE_PATH, {name: wm for name, wm in updated.items() if wm is not None})
    print(f"Load {load_id} complete.")


if __name__ == "__main__":
    main()