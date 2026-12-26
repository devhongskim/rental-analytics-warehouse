{{ config(tags=['reconciliation']) }}
-- For every table except payment: the row count the source reported at the latest extract
-- must equal the row count in its staging model. Payment is checked separately, because its
-- extraction cannot see deletes (see ADR-004).
with latest_audit as (
    select table_name, source_row_count
    from {{ ref('stg_load_audit') }}
    qualify row_number() over (partition by table_name order by load_id desc) = 1
),

warehouse as (
    select 'customer' as table_name, count(*) as warehouse_rows from {{ ref('stg_customer') }}
    union all select 'address',       count(*) from {{ ref('stg_address') }}
    union all select 'city',          count(*) from {{ ref('stg_city') }}
    union all select 'country',       count(*) from {{ ref('stg_country') }}
    union all select 'film',          count(*) from {{ ref('stg_film') }}
    union all select 'category',      count(*) from {{ ref('stg_category') }}
    union all select 'film_category', count(*) from {{ ref('stg_film_category') }}
    union all select 'inventory',     count(*) from {{ ref('stg_inventory') }}
    union all select 'rental',        count(*) from {{ ref('stg_rental') }}
    union all select 'staff',         count(*) from {{ ref('stg_staff') }}
    union all select 'store',         count(*) from {{ ref('stg_store') }}
)

select a.table_name, a.source_row_count, w.warehouse_rows
from latest_audit as a
join warehouse as w on w.table_name = a.table_name
where a.source_row_count <> w.warehouse_rows