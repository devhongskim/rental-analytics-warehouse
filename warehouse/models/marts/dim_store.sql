-- Type 1: one row per store, current values only.
select
    {{ dbt_utils.generate_surrogate_key(['s.store_id']) }} as store_key,
    s.store_id,
    s.manager_staff_id,
    loc.address_line1,
    loc.district,
    loc.city_name,
    loc.country_name
from {{ ref('stg_store') }} as s
join {{ ref('int_address_location') }} as loc on loc.address_id = s.address_id