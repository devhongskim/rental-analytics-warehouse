select
    cast(rental_id as integer)       as rental_id,
    cast(rental_date as timestamptz) as rental_date,
    cast(inventory_id as integer)    as inventory_id,
    cast(customer_id as integer)     as customer_id,
    cast(return_date as timestamptz) as return_date,
    cast(staff_id as integer)        as staff_id,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'rental') }}
qualify row_number() over (
    partition by rental_id
    order by last_update desc, _load_id desc
) = 1