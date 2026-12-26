{{ config(tags=['reconciliation']) }}
-- The warehouse must never hold FEWER payments, or a smaller total, than the source reported
-- at the latest extract. That would mean data was lost, so this fails the build.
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

select a.source_row_count, w.warehouse_rows, a.source_amount_total, w.warehouse_total
from latest_audit as a
cross join warehouse as w
where w.warehouse_rows < a.source_row_count
   or w.warehouse_total < a.source_amount_total