-- Address flattened with its city and country, written once and reused by every dimension
-- that has an address (store, staff, customer).
select
    a.address_id,
    a.address_line1,
    a.address_line2,
    a.district,
    a.postal_code,
    ci.city_name,
    co.country_name,
    -- The newest change to any of the three rows. If a city is renamed, the address
    -- row itself does not change, so the location's "last changed" time must look at all three.
    greatest(a.last_update, ci.last_update, co.last_update) as location_last_update
from {{ ref('stg_address') }} as a
join {{ ref('stg_city') }} as ci on ci.city_id = a.city_id
join {{ ref('stg_country') }} as co on co.country_id = ci.country_id