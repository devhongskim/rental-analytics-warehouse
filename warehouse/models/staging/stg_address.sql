select
    cast(address_id as integer)      as address_id,
    cast(address as varchar)         as address_line1,
    cast(address2 as varchar)        as address_line2,
    cast(district as varchar)        as district,
    cast(city_id as integer)         as city_id,
    cast(postal_code as varchar)     as postal_code,
    cast(phone as varchar)           as phone,
    cast(last_update as timestamptz) as last_update,
    _load_id,
    cast(_extracted_at as timestamptz) as _extracted_at
from {{ source('raw', 'address') }}
qualify row_number() over (
    partition by address_id
    order by last_update desc, _load_id desc
) = 1