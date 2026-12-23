-- Business question 2: revenue by the city each customer lived in when they paid,
-- compared with the city they live in today. Lists only the cities where the two differ.
-- This is the proof that Type 2 history changes the answer.
with at_the_time as (
    -- The customer version stored on each payment is the one valid when it happened.
    select c.city_name, c.country_name, sum(p.amount) as revenue
    from {{ ref('fct_payment') }} as p
    join {{ ref('dim_customer') }} as c on c.customer_key = p.customer_key
    group by c.city_name, c.country_name
),

today as (
    -- Same payments, but each customer's current version decides the city.
    select cur.city_name, cur.country_name, sum(p.amount) as revenue
    from {{ ref('fct_payment') }} as p
    join {{ ref('dim_customer') }} as c   on c.customer_key = p.customer_key
    join {{ ref('dim_customer') }} as cur on cur.customer_id = c.customer_id and cur.is_current
    group by cur.city_name, cur.country_name
)

select
    coalesce(a.city_name, t.city_name)       as city_name,
    coalesce(a.country_name, t.country_name) as country_name,
    coalesce(a.revenue, 0)                   as revenue_at_the_time,
    coalesce(t.revenue, 0)                   as revenue_by_city_today,
    coalesce(t.revenue, 0) - coalesce(a.revenue, 0) as difference
from at_the_time as a
full outer join today as t
    on t.city_name = a.city_name and t.country_name = a.country_name
where coalesce(a.revenue, 0) <> coalesce(t.revenue, 0)
order by abs(coalesce(t.revenue, 0) - coalesce(a.revenue, 0)) desc