select
    cast(film_id as integer)                as film_id,
    cast(title as varchar)                  as title,
    cast(description as varchar)            as description,
    cast(release_year as integer)           as release_year,
    cast(language_id as integer)            as language_id,
    cast(original_language_id as integer)   as original_language_id,
    cast(rental_duration as integer)        as rental_duration_days,
    cast(rental_rate as decimal(4, 2))      as rental_rate,
    cast(length as integer)                 as length_minutes,
    cast(replacement_cost as decimal(5, 2)) as replacement_cost,
    cast(rating as varchar)                 as rating,
    array_to_string(special_features, ',')  as special_features,
    cast(last_update as timestamptz)        as last_update,
    _load_id,
    cast(_extracted_at as timestamptz)      as _extracted_at
from {{ source('raw', 'film') }}
qualify row_number() over (
    partition by film_id
    order by last_update desc, _load_id desc
) = 1