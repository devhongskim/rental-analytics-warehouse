-- Which payments account for the difference between the two city-revenue answers:
-- payments made before a customer moved, credited to the old city "at the time" and to
-- the new city "today".
select
    c.customer_id,
    c.city_name    as city_at_the_time,
    cur.city_name  as city_today,
    count(*)       as payments,
    sum(p.amount)  as revenue
from {{ ref('fct_payment') }} as p
join {{ ref('dim_customer') }} as c   on c.customer_key = p.customer_key
join {{ ref('dim_customer') }} as cur on cur.customer_id = c.customer_id and cur.is_current
where c.city_name <> cur.city_name
   or c.country_name <> cur.country_name
group by c.customer_id, c.city_name, cur.city_name
order by c.customer_id