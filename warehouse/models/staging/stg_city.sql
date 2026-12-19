select
    cast(city_id as integer)         as city_id,
    cast(city as varchar)            as city_name,
    cast(country_id as integer)      as country_id,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'city') }}
qualify row_number() over (
    partition by city_id
    order by last_update desc, _load_id desc
) = 1