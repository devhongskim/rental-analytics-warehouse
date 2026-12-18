"""Extract functions: watermarks, query building, fetching and writing."""
import pyarrow as pa
import pyarrow.parquet as pq
import json
from datetime import datetime, timedelta
from pathlib import Path

INCREMENTAL_OVERLAP = timedelta(minutes=5)
APPEND_OVERLAP_IDS = 100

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


# ---------- Watermarks ----------

def read_watermarks(path):
    """Load saved watermarks. A missing file means nothing has been extracted yet."""
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def save_watermarks(path, watermarks):
    """Write watermarks safely: write a temporary file, then swap it into place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(watermarks, indent=2))
    tmp.replace(path)


# ---------- Building the query ----------

def window_start(table, saved):
    """Pure function: where this run's window begins, overlap included.

    Returns None when there is no lower bound: a full table, or the first run.
    """
    if table.strategy == "full" or saved is None:
        return None
    if table.strategy == "incremental":
        return datetime.fromisoformat(saved) - INCREMENTAL_OVERLAP
    if table.strategy == "append":
        return max(int(saved) - APPEND_OVERLAP_IDS, 0)
    raise ValueError(f"Unknown strategy: {table.strategy}")


def build_query(table, start, upper):
    """Pure function: the SELECT for one table. Values go in params, never in the SQL text."""
    for name in (table.name, *table.columns, *table.key):
        if not name.isidentifier():
            raise ValueError(f"Unsafe name in config: {name!r}")

    columns = ", ".join(table.columns)
    order_by = ", ".join(table.key)

    if table.strategy == "full":
        return f"SELECT {columns} FROM {table.name} ORDER BY {order_by}", {}

    conditions = [f"{table.cursor_column} <= %(upper)s"]
    params = {"upper": upper}
    if start is not None:
        conditions.insert(0, f"{table.cursor_column} > %(start)s")
        params["start"] = start

    where = " AND ".join(conditions)
    return f"SELECT {columns} FROM {table.name} WHERE {where} ORDER BY {order_by}", params


# ---------- Reading from the source ----------

def get_upper_bounds(cur):
    """Freeze this run's upper edges using the database's own clock and sequence."""
    cur.execute("SELECT now(), (SELECT max(payment_id) FROM payment)")
    db_now, max_payment_id = cur.fetchone()
    return {"incremental": db_now, "append": max_payment_id}


def fetch_rows(cur, sql, params):
    cur.execute(sql, params)
    return cur.fetchall()


def get_source_stats(cur, table):
    """Source totals, saved in the audit record for later reconciliation."""
    if table.name == "payment":
        cur.execute("SELECT COUNT(*), SUM(amount) FROM payment")
        count, amount = cur.fetchone()
        return count, amount
    cur.execute(f"SELECT COUNT(*) FROM {table.name}")
    return cur.fetchone()[0], None


# ---------- Writing to the landing zone ----------

def rows_to_table(table, rows, load_id, extracted_at):
    """Pure function: turn fetched rows into an Arrow table, plus two lineage columns."""
    data = {col: [row[i] for row in rows] for i, col in enumerate(table.columns)}
    data["_load_id"] = [load_id] * len(rows)
    data["_extracted_at"] = [extracted_at] * len(rows)
    return pa.table(data)


def write_parquet(arrow_table, landing_dir, table_name, load_id):
    """Write under a temporary name, then rename, so no one ever reads a half-written file."""
    folder = Path(landing_dir) / table_name / f"load_id={load_id}"
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / f"{table_name}.parquet"
    if final.exists():
        raise FileExistsError(f"Refusing to overwrite landed file: {final}")
    tmp = folder / f"{table_name}.parquet.tmp"
    pq.write_table(arrow_table, tmp)
    tmp.replace(final)
    return final


def write_audit(records, landing_dir, load_id):
    """One row per table for this run, recording what was extracted and the source totals."""
    folder = Path(landing_dir) / "_audit" / f"load_id={load_id}"
    folder.mkdir(parents=True, exist_ok=True)
    final = folder / "audit.parquet"
    if final.exists():
        raise FileExistsError(f"Refusing to overwrite audit file: {final}")
    tmp = folder / "audit.parquet.tmp"
    pq.write_table(pa.Table.from_pylist(records, schema=AUDIT_SCHEMA), tmp)
    tmp.replace(final)
    return final