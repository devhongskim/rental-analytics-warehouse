"""Load landed Parquet files into Snowflake's raw tables.

For every file in the landing zone, PUT uploads it to an internal stage (a file that is
already there is skipped). Then COPY INTO loads each table. COPY INTO keeps a load history
per table and skips files it has already loaded, so running this twice is safe.

Usage: python -m extract_load.load_snowflake
"""
import os
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
LANDING = ROOT / "landing"
RAW_DDL = ROOT / "warehouse" / "snowflake" / "raw_tables.sql"
STAGE = "raw.landing_stage"

# landing folder -> raw table
TABLES = {
    "customer": "customer", "address": "address", "city": "city",
    "country": "country", "film": "film", "category": "category",
    "film_category": "film_category", "inventory": "inventory",
    "rental": "rental", "payment": "payment", "staff": "staff",
    "store": "store", "_audit": "load_audit",
}


def connect():
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema="RAW",
    )


def main():
    with connect() as conn:
        # Stage, file format and raw tables, created if missing.
        for _ in conn.execute_string(RAW_DDL.read_text()):
            pass

        cur = conn.cursor()
        for folder, table in TABLES.items():
            files = sorted((LANDING / folder).glob("load_id=*/*.parquet"))

            # Upload. Each file keeps its load_id folder, so files with the same name
            # from different runs don't collide in the stage.
            for f in files:
                cur.execute(
                    f"put 'file://{f.as_posix()}' '@{STAGE}/{folder}/{f.parent.name}/' "
                    "auto_compress = false overwrite = false"
                )

            # Load. Files already in this table's load history are skipped.
            cur.execute(
                f"copy into raw.{table} from '@{STAGE}/{folder}/' "
                "file_format = (format_name = 'raw.parquet_format') "
                "match_by_column_name = case_insensitive"
            )
            cols = [d[0].lower() for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
            loaded = [r for r in rows if r.get("status") == "LOADED"]
            new_rows = sum(r["rows_loaded"] for r in loaded)
            print(f"{table:<14} files {len(files):>4}   newly loaded {len(loaded):>4}   rows {new_rows:>7}")


if __name__ == "__main__":
    main()