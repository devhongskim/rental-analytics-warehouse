{{ config(materialized='incremental', unique_key='rental_id') }}

-- One row per rental. Incremental with updates: a rental lands again when it is returned,
-- and unique_key replaces the existing row so return_date and the measures are updated.
with rentals as (
    select *
    from {{ ref('stg_rental') }}
    {% if is_incremental() %}
    where _extracted_at > (
        select {{ dbt.dateadd('day', -1, 'max(_extracted_at)') }} from {{ this }}
    )
    {% endif %}
)

select
    r.rental_id,
    d.date_key,
    c.customer_key,
    f.film_key,
    s.store_key,
    st.staff_key,
    r.rental_date,
    r.return_date,
    r.return_date is not null as is_returned,
    {{ dbt.datediff('r.rental_date', 'r.return_date', 'hour') }} / 24.0 as days_out,
    -- Source profile: 116 return dates were capped at the dataset's last second, so their
    -- true return time is unknown. Flagged so duration metrics can exclude them.
    r.return_date = cast('2026-07-28 23:59:59+00' as timestamptz) as is_return_capped,
    {{ dbt.datediff('r.rental_date', 'r.return_date', 'hour') }} / 24.0
        >= f.rental_duration_days as is_late,
    r._extracted_at
from rentals as r
join {{ ref('stg_inventory') }} as i on i.inventory_id = r.inventory_id
join {{ ref('dim_date') }} as d
    on d.date_day = {{ to_utc_date('r.rental_date') }}
-- Point-in-time joins: the customer and film versions valid when the rental happened.
join {{ ref('dim_customer') }} as c
    on  c.customer_id = r.customer_id
    and r.rental_date >= c.valid_from
    and r.rental_date <  c.valid_to
join {{ ref('dim_film') }} as f
    on  f.film_id = i.film_id
    and r.rental_date >= f.valid_from
    and r.rental_date <  f.valid_to
join {{ ref('dim_store') }} as s  on s.store_id = i.store_id
join {{ ref('dim_staff') }} as st on st.staff_id = r.staff_id