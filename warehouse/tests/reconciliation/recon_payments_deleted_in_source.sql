{{ config(tags=['reconciliation'], severity='warn') }}
-- The warehouse holding MORE payments than the source means payments were deleted in the
-- source. The extraction cannot see deletes (known limit, ADR-004), so this warns and shows
-- the gap instead of failing.
with latest_audit as (
    select source_row_count, source_amount_total
    from {{ ref('stg_load_audit') }}
    where table_name = 'payment'
    qualify row_number() over (order by load_id desc) = 1
),

warehouse as (
    select count(*) as warehouse_rows, sum(amount) as warehouse_total
    from {{ ref('fct_payment') }}
)

select
    w.warehouse_rows - a.source_row_count       as payments_deleted_in_source,
    w.warehouse_total - a.source_amount_total   as amount_deleted_in_source
from latest_audit as a
cross join warehouse as w
where w.warehouse_rows > a.source_row_count