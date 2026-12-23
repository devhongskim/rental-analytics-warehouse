-- Type 2: one row per version of each film, computed from the landed change history.
with versions as (
    select
        *,
        row_number() over (partition by film_id order by version_at) as version_number,
        lead(version_at) over (partition by film_id order by version_at) as next_version_at
    from {{ ref('stg_film_versions') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['film_id', 'version_at']) }} as film_key,
    film_id,
    title,
    rating,
    rental_rate,
    rental_duration_days,
    length_minutes,
    replacement_cost,
    case when version_number = 1
         then cast('1900-01-01 00:00:00+00' as timestamptz)
         else version_at
    end as valid_from,
    coalesce(next_version_at, cast('9999-12-31 00:00:00+00' as timestamptz)) as valid_to,
    next_version_at is null as is_current
from versions