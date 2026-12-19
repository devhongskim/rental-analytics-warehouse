select
    cast(inventory_id as integer)    as inventory_id,
    cast(film_id as integer)         as film_id,
    cast(store_id as integer)        as store_id,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'inventory') }}
qualify row_number() over (
    partition by inventory_id
    order by last_update desc, _load_id desc
) = 1