-- One row per customer with their current location, ready for the snapshot to track.
select
    c.customer_id,
    c.first_name,
    c.last_name,
    c.email,
    -- Source profile rule: active only when both flags agree.
    (c.active_bool and c.active_legacy = 1) as is_active,
    c.store_id,
    c.address_id,
    loc.address_line1,
    loc.district,
    loc.city_name,
    loc.country_name,
    -- A move updates the customer row, but an address edited in place does not.
    -- Taking the newest of both makes the snapshot notice either kind of change.
    greatest(c.last_update, loc.location_last_update) as changed_at
from {{ ref('stg_customer') }} as c
join {{ ref('int_address_location') }} as loc on loc.address_id = c.address_id