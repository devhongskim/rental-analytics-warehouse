"""Print seconds per model from a dbt run_results.json.
Usage: python -m scripts.model_timings warehouse/target/run_results.json
"""
import json
import sys

results = json.load(open(sys.argv[1]))["results"]
for r in sorted(results, key=lambda r: -r["execution_time"]):
    if r["unique_id"].startswith(("model.", "snapshot.")):
        print(f"{r['unique_id'].split('.')[-1]:<28} {r['execution_time']:>7.2f}s  {r['status']}")