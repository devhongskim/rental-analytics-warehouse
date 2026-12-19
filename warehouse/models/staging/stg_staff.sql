select
    cast(staff_id as integer)        as staff_id,
    cast(first_name as varchar)      as first_name,
    cast(last_name as varchar)       as last_name,
    cast(address_id as integer)      as address_id,
    cast(email as varchar)           as email,
    cast(store_id as integer)        as store_id,
    cast(active as boolean)          as is_active,
    cast(username as varchar)        as username,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'staff') }}
qualify row_number() over (
    partition by staff_id
    order by last_update desc, _load_id desc
) = 1