# ADR-005: Running dbt under Airflow

**Status:** Accepted

## Context
The pipeline (extract and dbt) has to run inside the Astro Airflow image. dbt and Airflow both
depend on many of the same libraries, often at conflicting versions.

## Decision
- The pipeline gets its own Python virtual environment in the image (`pipeline_venv`), installed
  from `airflow/requirements-pipeline.txt`. Airflow's own environment is untouched.
- The DAG has three BashOperator tasks that call that environment: extract_load, dbt_build
  (everything except reconciliation) and reconcile (reconciliation tests only).
- The project's code is mounted into the scheduler container, not copied into the image, so
  code changes take effect without a rebuild.

## Consequences
- No dependency conflicts between dbt and Airflow, and each can be upgraded separately.
- Airflow sees dbt as one task. If one model fails, the whole dbt_build task fails and is
  retried as a unit, and per-model detail is only in the dbt log.
- requirements-pipeline.txt duplicates the root requirements.txt (minus pytest) and must be kept
  in step.

## Alternative: a dbt-aware integration (Astronomer Cosmos)
Cosmos turns each dbt model and test into its own Airflow task. It would add per-model status
and retries in the Airflow UI, and the ability to re-run one failed model. It costs a much larger
DAG, slower parsing, and another dependency. For about 25 models, one task is simpler; at
hundreds of models, per-model visibility would be worth it.