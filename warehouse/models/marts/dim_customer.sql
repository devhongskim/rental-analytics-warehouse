-- Type 2: one row per version of each customer, built on the dbt snapshot.
with versions as (
    select
        *,
        row_number() over (partition by customer_id order by dbt_valid_from) as version_number
    from {{ ref('customer_snapshot') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['customer_id', 'dbt_valid_from']) }} as customer_key,
    customer_id,
    first_name,
    last_name,
    first_name || ' ' || last_name as full_name,
    email,
    is_active,
    store_id,
    address_line1,
    district,
    city_name,
    country_name,
    -- The first version is stretched back to the distant past, so rentals from before
    -- snapshots started still find a version to join to.
    case when version_number = 1
         then cast('1900-01-01 00:00:00+00' as timestamptz)
         else dbt_valid_from
    end as valid_from,
    coalesce(dbt_valid_to, cast('9999-12-31 00:00:00+00' as timestamptz)) as valid_to,
    dbt_valid_to is null as is_current
from versions