select
    cast(store_id as integer)         as store_id,
    cast(manager_staff_id as integer) as manager_staff_id,
    cast(address_id as integer)       as address_id,
    cast(last_update as timestamptz)  as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'store') }}
qualify row_number() over (
    partition by store_id
    order by last_update desc, _load_id desc
) = 1