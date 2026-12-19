select
    cast(category_id as integer)     as category_id,
    cast(name as varchar)            as category_name,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'category') }}
qualify row_number() over (
    partition by category_id
    order by last_update desc, _load_id desc
) = 1