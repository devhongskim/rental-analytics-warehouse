-- Type 1: one row per staff member, current values only.
select
    {{ dbt_utils.generate_surrogate_key(['st.staff_id']) }} as staff_key,
    st.staff_id,
    st.first_name,
    st.last_name,
    st.first_name || ' ' || st.last_name as full_name,
    st.email,
    st.is_active,
    st.store_id,
    loc.city_name,
    loc.country_name
from {{ ref('stg_staff') }} as st
join {{ ref('int_address_location') }} as loc on loc.address_id = st.address_id