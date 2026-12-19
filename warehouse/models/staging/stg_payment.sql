-- payment has no last_update: rows are never edited, so any copy of a payment_id is
-- identical. The newest load is kept so the choice is deterministic.
select
    cast(payment_id as integer)       as payment_id,
    cast(customer_id as integer)      as customer_id,
    cast(staff_id as integer)         as staff_id,
    cast(rental_id as integer)        as rental_id,
    cast(amount as decimal(5, 2))     as amount,
    cast(payment_date as timestamptz) as payment_date,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'payment') }}
qualify row_number() over (
    partition by payment_id
    order by _load_id desc
) = 1