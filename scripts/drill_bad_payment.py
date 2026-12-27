"""Failure drill: put one payment with a negative amount into the landing zone.

Usage: python -m scripts.drill_bad_payment
Undo:  delete the folder it prints, then rebuild fct_payment with --full-refresh.
"""
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

LOAD_ID = "20991231T000000000000Z_drill"
folder = Path("landing") / "payment" / f"load_id={LOAD_ID}"
folder.mkdir(parents=True, exist_ok=True)

now = datetime.now(timezone.utc)
row = {
    "payment_id": [99999999],
    "customer_id": [182],
    "staff_id": [1],
    "rental_id": [4591],
    "amount": [Decimal("-5.00")],   # breaks assert_no_negative_payments
    "payment_date": [now],
    "_load_id": [LOAD_ID],
    "_extracted_at": [now],
}
pq.write_table(pa.table(row), folder / "payment.parquet")
print(f"Bad payment written to {folder}")