from datetime import datetime, timezone

import pytest
import pyarrow.parquet as pq

from extract_load.config import TableConfig
from extract_load.extract import (
    APPEND_OVERLAP_IDS,
    INCREMENTAL_OVERLAP,
    build_query,
    read_watermarks,
    rows_to_table,
    save_watermarks,
    window_start,
    write_audit,
    AUDIT_SCHEMA,
    write_parquet,

)

INC = TableConfig("customer", ("customer_id",), ("customer_id", "email", "last_update"),
                  "incremental", "last_update")
APP = TableConfig("payment", ("payment_id",), ("payment_id", "amount"), "append", "payment_id")
FULL = TableConfig("city", ("city_id",), ("city_id", "city"), "full")
UPPER = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def test_audit_schema_is_fixed_even_when_values_are_missing(tmp_path):
    record = {
        "load_id": "L1", "table_name": "city", "strategy": "full",
        "watermark_from": None, "watermark_to": None,
        "rows_extracted": 0, "source_row_count": 600,
        "source_amount_total": None, "extracted_at": UPPER,
    }
    path = write_audit([record], tmp_path, "L1")
    assert pq.read_schema(path).field("watermark_from").type == "string"


def test_full_table_has_no_filter():
    sql, params = build_query(FULL, None, None)
    assert "WHERE" not in sql
    assert params == {}


def test_first_incremental_run_has_only_an_upper_bound():
    sql, params = build_query(INC, None, UPPER)
    assert "last_update <= %(upper)s" in sql
    assert "start" not in params


def test_later_incremental_run_has_both_bounds():
    sql, params = build_query(INC, UPPER, UPPER)
    assert "last_update > %(start)s AND last_update <= %(upper)s" in sql
    assert set(params) == {"start", "upper"}


def test_incremental_window_starts_before_the_watermark():
    saved = "2026-12-17T10:00:00+00:00"
    assert window_start(INC, saved) == datetime.fromisoformat(saved) - INCREMENTAL_OVERLAP


def test_append_window_overlaps_but_never_goes_below_zero():
    assert window_start(APP, 5000) == 5000 - APPEND_OVERLAP_IDS
    assert window_start(APP, 10) == 0


def test_query_selects_exactly_the_configured_columns():
    sql, _ = build_query(INC, None, UPPER)
    assert sql.startswith("SELECT customer_id, email, last_update FROM customer")


def test_unsafe_name_is_rejected():
    bad = TableConfig("customer; DROP TABLE x", ("id",), ("id",), "full")
    with pytest.raises(ValueError):
        build_query(bad, None, None)


def test_watermarks_missing_file_then_round_trip(tmp_path):
    path = tmp_path / "_state" / "watermarks.json"
    assert read_watermarks(path) == {}

    saved = {"customer": "2026-12-17T10:00:00+00:00", "payment": 91900}
    save_watermarks(path, saved)
    assert read_watermarks(path) == saved

def test_rows_to_table_adds_lineage_columns():
    rows = [(1, "a@example.com", UPPER), (2, None, UPPER)]
    t = rows_to_table(INC, rows, "LOAD1", UPPER)
    assert t.num_rows == 2
    assert t.column_names == ["customer_id", "email", "last_update", "_load_id", "_extracted_at"]
    assert t.column("_load_id").to_pylist() == ["LOAD1", "LOAD1"]

def test_write_parquet_refuses_to_overwrite(tmp_path):
    t = rows_to_table(INC, [(1, "a@example.com", UPPER)], "LOAD1", UPPER)
    write_parquet(t, tmp_path, "customer", "LOAD1")
    with pytest.raises(FileExistsError):
        write_parquet(t, tmp_path, "customer", "LOAD1")