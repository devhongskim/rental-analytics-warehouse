"""Compare a landed table with the source: total rows, distinct keys, exact duplicates.

Usage: python -m scripts.check_landing rental rental_id
"""
import sys

import duckdb

from extract_load.db import connect


def main(table, key):
    files = (
        f"read_parquet('landing/{table}/*/*.parquet', "
        f"union_by_name=true, hive_partitioning=false)"
    )

    total, distinct = duckdb.sql(
        f"SELECT count(*), count(DISTINCT {key}) FROM {files}"
    ).fetchall()[0]

    # Exact duplicates: identical source columns landed more than once.
    # Lineage columns differ between loads, so they are left out of the comparison.
    (exact_dupes,) = duckdb.sql(f"""
        SELECT coalesce(sum(n - 1), 0)
        FROM (
            SELECT *, count(*) AS n
            FROM (SELECT * EXCLUDE (_load_id, _extracted_at) FROM {files})
            GROUP BY ALL
            HAVING count(*) > 1
        )
    """).fetchall()[0]

    with connect() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT count(*) FROM {table}")
        (source,) = cur.fetchone()

    print(f"Source rows:          {source:>8,}")
    print(f"Landed rows (total):  {total:>8,}")
    print(f"Distinct {key}:{distinct:>{21 - len(key)},}")
    print(f"Exact duplicates:     {exact_dupes:>8,}")
    print(f"Changed versions:     {total - distinct - exact_dupes:>8,}")
    print("PASS: no rows lost" if distinct == source else "FAIL: distinct keys != source rows")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])