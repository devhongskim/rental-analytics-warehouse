"""
## rental_warehouse_daily

Runs the rental analytics warehouse once a day, in three steps:

1. **extract_load:** copy rows changed since the last run from the Pagila source into the
   landing zone, and move the watermarks.
2. **dbt_build:** build staging, history and marts, and run every data test except
   reconciliation.
3. **reconcile:** compare the warehouse with what the source reported at extract time.

See docs/runbook.md for what to do when a task fails.
"""
import logging
import os
from datetime import timedelta

import requests
from pendulum import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag

PROJECT = "/usr/local/airflow/project"
VENV = "/usr/local/airflow/pipeline_venv/bin"

log = logging.getLogger(__name__)


def notify_failure(context):
    """Post a short message to Slack when a task fails (after its retries are used up).
    Set SLACK_WEBHOOK_URL in airflow/.env to turn it on; without it, the failure is only logged."""
    ti = context["task_instance"]
    message = (
        f":red_circle: {ti.dag_id}.{ti.task_id} failed "
        f"(run {context['dag_run'].run_id}, try {ti.try_number})"
    )
    log.error(message)
    webhook = os.environ.get("SLACK_WEBHOOK_URL")
    if webhook:
        requests.post(webhook, json={"text": message}, timeout=10)


@dag(
    dag_id="rental_warehouse_daily",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,        # do not backfill every missed day since start_date
    max_active_runs=1,    # never let two runs touch the watermarks or the warehouse at once
    default_args={
        "owner": "data-engineering",
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
        "on_failure_callback": notify_failure,
    },
    doc_md=__doc__,
    tags=["rental-warehouse"],
    params={"fail_after_write": False},   # drill switch: crash the extract on its first try
)
def rental_warehouse_daily():
    extract_load = BashOperator(
        task_id="extract_load",
        bash_command=(
            f"cd {PROJECT} && {VENV}/python -m extract_load.run "
            "{{ '--fail-after-write' if params.fail_after_write and ti.try_number == 1 else '' }}"
        ),
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"cd {PROJECT}/warehouse && "
            f"{VENV}/dbt build --profiles-dir . --exclude tag:reconciliation"
        ),
    )

    reconcile = BashOperator(
        task_id="reconcile",
        bash_command=(
            f"cd {PROJECT}/warehouse && "
            f"{VENV}/dbt test --profiles-dir . --select tag:reconciliation"
        ),
    )

    extract_load >> dbt_build >> reconcile


rental_warehouse_daily()