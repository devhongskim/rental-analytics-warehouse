select
    cast(customer_id as integer)     as customer_id,
    cast(store_id as integer)        as store_id,
    cast(first_name as varchar)      as first_name,
    cast(last_name as varchar)       as last_name,
    cast(email as varchar)           as email,
    cast(address_id as integer)      as address_id,
    cast(activebool as boolean)      as active_bool,
    cast(active as integer)          as active_legacy,
    cast(create_date as date)        as created_on,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'customer') }}
qualify row_number() over (
    partition by customer_id
    order by last_update desc, _load_id desc
) = 1