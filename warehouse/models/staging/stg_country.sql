select
    cast(country_id as integer)      as country_id,
    cast(country as varchar)         as country_name,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'country') }}
qualify row_number() over (
    partition by country_id
    order by last_update desc, _load_id desc
) = 1