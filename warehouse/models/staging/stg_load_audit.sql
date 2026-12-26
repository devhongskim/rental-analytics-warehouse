-- One row per table per extract run, as written by extract_load. Used for reconciliation:
-- what the source held at extract time, compared with what the warehouse holds.
select
    cast(load_id as varchar)                    as load_id,
    cast(table_name as varchar)                 as table_name,
    cast(strategy as varchar)                   as strategy,
    cast(rows_extracted as bigint)              as rows_extracted,
    cast(source_row_count as bigint)            as source_row_count,
    cast(source_amount_total as decimal(12, 2)) as source_amount_total,
    cast(extracted_at as timestamptz)           as extracted_at
from {{ source('raw', 'load_audit') }}