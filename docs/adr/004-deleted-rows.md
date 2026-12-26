# ADR-004: Deleted rows

**Status:** Accepted

## Context
Extraction asks the source only for rows that are new or changed (last_update, or a higher
payment_id). A row that is hard-deleted in the source leaves nothing to find, so the
warehouse keeps it.

## Measurement
The simulator's --with-deletes option deleted one payment, followed by a normal extract and
dbt build:

| | Source (latest audit) | Warehouse | Gap |
|---|---|---|---|
| Payments | 51,264 | 51,265 | +1 |
| Total | $171,567.36 | $171,572.35 | +$4.99 |

The payment reconciliation test caught it. The rentals-without-payment warning stayed at 750
instead of 751, showing the warehouse had no idea the payment was gone.

## Options
1. **Accept and monitor:** keep the gap visible with a warning, and document it.
2. **Key comparison:** each run, also extract the full list of current payment IDs, and flag
   warehouse rows whose ID has disappeared. Simple to build, but the list grows with the
   table, so it suits small and medium tables.
3. **Change data capture (CDC):** read the database's change log, which records deletes.
   Catches everything without re-listing IDs, at the cost of extra infrastructure
   (for example Debezium and Kafka). Usual at scale.
4. **Soft deletes in the source:** the application marks a payment as voided instead of
   erasing it. That is an ordinary update, which the existing extraction already catches.
   Common for financial records, which are usually kept for audit reasons. This is a decision
   for the application team, not the pipeline.

## Decision
Option 1 for this project. Payment reconciliation is split in two:
- **recon_payments_missing fails the build** if the warehouse holds fewer payments or a smaller
  total than the source. That would mean data was lost.
- **recon_payments_deleted_in_source warns** if the warehouse holds more, and reports how many
  payments and how much money were deleted in the source.

Deletes are tolerated and visible; losses still stop the build.

## Consequences
- After a hard delete, revenue in the warehouse is overstated by the deleted amount until the
  limit is fixed. The warning shows exactly by how much.
- In production, the preferred fix is soft deletes in the payments application (financial
  records should not be erased), then CDC at scale, or a key comparison for smaller tables.
- CDC is listed as this project's stretch goal.