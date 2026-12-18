from datetime import datetime, timezone

from extract_load.config import TableConfig
from extract_load.run import new_watermark

INC = TableConfig("customer", ("customer_id",), ("customer_id",), "incremental", "last_update")
APP = TableConfig("payment", ("payment_id",), ("payment_id",), "append", "payment_id")
FULL = TableConfig("city", ("city_id",), ("city_id",), "full")


def test_incremental_watermark_is_the_frozen_upper_bound():
    upper = datetime(2026, 12, 17, 23, 40, tzinfo=timezone.utc)
    assert new_watermark(INC, None, upper) == upper.isoformat()


def test_append_watermark_never_goes_backwards():
    assert new_watermark(APP, 5000, 4990) == 5000  # highest payment was deleted
    assert new_watermark(APP, 5000, 5100) == 5100
    assert new_watermark(APP, None, 5100) == 5100  # first run


def test_full_tables_have_no_watermark():
    assert new_watermark(FULL, None, None) is None