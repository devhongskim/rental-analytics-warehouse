"""Connect to the source database and print row counts for the core tables."""
import os

import psycopg
from psycopg import sql
from dotenv import load_dotenv

TABLES = ["customer", "film", "rental", "payment", "inventory"]


def main():
    load_dotenv()  # reads .env into environment variables

    with psycopg.connect(
        host=os.environ["SOURCE_DB_HOST"],
        port=os.environ["SOURCE_DB_PORT"],
        dbname=os.environ["SOURCE_DB_NAME"],
        user=os.environ["SOURCE_DB_USER"],
        password=os.environ["SOURCE_DB_PASSWORD"],
    ) as conn:
        with conn.cursor() as cur:
            for table in TABLES:
                query = sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
                cur.execute(query)
                (count,) = cur.fetchone()
                print(f"{table:<10} {count:>8,}")


if __name__ == "__main__":
    main()