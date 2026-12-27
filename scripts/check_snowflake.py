"""Connect to Snowflake as pipeline_user and print who and where we are."""
import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

with snowflake.connector.connect(
    account=os.environ["SNOWFLAKE_ACCOUNT"],
    user=os.environ["SNOWFLAKE_USER"],
    private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
    role=os.environ["SNOWFLAKE_ROLE"],
    warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
    database=os.environ["SNOWFLAKE_DATABASE"],
) as conn:
    row = conn.cursor().execute(
        "select current_user(), current_role(), current_warehouse(), "
        "current_database(), current_version()"
    ).fetchone()
    print("user, role, warehouse, database, version:")
    print(row)