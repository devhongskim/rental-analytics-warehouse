{{ config(severity='warn') }}
-- Source profile: one city holds about 39% of customers. Warn when any city holds more than
-- 10% of current customers, since revenue by city would be distorted.
with by_city as (
    select city_name, country_name, count(*) as customers
    from {{ ref('dim_customer') }}
    where is_current
    group by city_name, country_name
),
total as (
    select count(*) as customers from {{ ref('dim_customer') }} where is_current
)
select b.city_name, b.country_name, b.customers, t.customers as total_customers
from by_city as b
cross join total as t
where b.customers > 0.10 * t.customers