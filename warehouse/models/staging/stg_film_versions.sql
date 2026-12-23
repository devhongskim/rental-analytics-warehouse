-- Every distinct version of each film that has ever landed, not only the newest.
-- Exact duplicates (same film, same last_update) are reduced to one row.
select
    cast(film_id as integer)                as film_id,
    cast(title as varchar)                  as title,
    cast(rating as varchar)                 as rating,
    cast(rental_rate as decimal(4, 2))      as rental_rate,
    cast(rental_duration as integer)        as rental_duration_days,
    cast(length as integer)                 as length_minutes,
    cast(replacement_cost as decimal(5, 2)) as replacement_cost,
    cast(last_update as timestamptz)        as version_at
from {{ source('raw', 'film') }}
qualify row_number() over (
    partition by film_id, last_update
    order by _load_id desc
) = 1