FROM astrocrpublic.azurecr.io/runtime:3.4-2

# The pipeline (extract + dbt) gets its own Python environment inside the image, so its
# packages never conflict with Airflow's own.
COPY requirements-pipeline.txt /tmp/requirements-pipeline.txt
RUN python -m venv /usr/local/airflow/pipeline_venv \
    && /usr/local/airflow/pipeline_venv/bin/pip install --no-cache-dir -r /tmp/requirements-pipeline.txt