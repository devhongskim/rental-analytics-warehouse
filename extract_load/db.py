"""Connection to the source database."""
import os

import psycopg
from dotenv import load_dotenv


def connect():
    load_dotenv()
    return psycopg.connect(
        host=os.environ["SOURCE_DB_HOST"],
        port=os.environ["SOURCE_DB_PORT"],
        dbname=os.environ["SOURCE_DB_NAME"],
        user=os.environ["SOURCE_DB_USER"],
        password=os.environ["SOURCE_DB_PASSWORD"],
        connect_timeout=10,
    )