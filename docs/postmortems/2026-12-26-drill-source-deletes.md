# Postmortem: rows deleted in the source (drill 3)

**Date:** 2026-12-26 · **Type:** planned failure drill

## Summary
A payment was deleted in the source and the pipeline ran. Every task was green. The only signal
was a warning inside the reconcile task's log.

## Timeline (America/New_York)
- **21:42** Simulator run (seed 95) with --with-deletes: payment 100853 deleted from the source.
- **~21:43** DAG triggered: extract_load, dbt_build and reconcile all green.
- **21:44** recon_payments_deleted_in_source found as a WARN in the reconcile log, reporting
  2 payments deleted in source (100853, plus 23811 from the Phase 5 test).

## Impact
fct_payment overstates revenue by the deleted payments' amounts. Nothing visible flagged it:
the DAG was green, and the failure callback only fires on failures.

## Root cause
The extract only asks the source for new or changed rows, so it cannot see deletes (ADR-004).
The warning designed to expose this sits inside a green task, where nobody looks.

## How it was detected
Only by opening the reconcile task's log. Left to the schedule, this could go unnoticed
indefinitely: until someone compared revenue with another system.

## Resolution
None. Deletes are a documented known limit (ADR-004). The two deleted payments were left in
place as evidence of it.

## What would prevent it
- Alert on warnings, not only failures: for example, read dbt's run_results.json after reconcile
  and post to Slack when a reconciliation check warned.
- Thresholds: `warn_if` for a few deletes and `error_if` for many, so a mass deletion stops the
  pipeline.
- Fix the gap at the source: soft deletes in the payments application, or change data capture
  (ADR-004).
- Lesson: a warning only protects you if a person sees it. Automation removed the person.