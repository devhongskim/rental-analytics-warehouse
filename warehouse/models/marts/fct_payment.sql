{{ config(materialized='incremental', unique_key='payment_id') }}

-- One row per payment. Incremental: after the first build, only payments landed since the
-- last build are processed. Payments are never edited, so this only ever adds rows.
with payments as (
    select *
    from {{ ref('stg_payment') }}
    {% if is_incremental() %}
    -- Everything landed since the last build, reaching back one day as a safety margin.
    -- Re-processed rows are harmless: unique_key replaces them instead of duplicating them.
    where _extracted_at > (
        select {{ dbt.dateadd('day', -1, 'max(_extracted_at)') }} from {{ this }}
    )
    {% endif %}
)

select
    p.payment_id,
    p.rental_id,                  -- kept for reaching the film through fct_rental
    d.date_key,
    c.customer_key,
    st.staff_key,
    s.store_key,
    p.amount,
    p.payment_date,
    p._extracted_at
from payments as p
join {{ ref('dim_date') }} as d
    on d.date_day = {{ to_utc_date('p.payment_date') }}
-- Source profile rule: the customer comes from the payment itself, not from its rental.
-- Point-in-time join: the customer version that was valid when the payment happened.
join {{ ref('dim_customer') }} as c
    on  c.customer_id = p.customer_id
    and p.payment_date >= c.valid_from
    and p.payment_date <  c.valid_to
join {{ ref('dim_staff') }} as st on st.staff_id = p.staff_id
join {{ ref('dim_store') }} as s  on s.store_id = st.store_id