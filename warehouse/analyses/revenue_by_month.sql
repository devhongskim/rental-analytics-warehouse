-- Business question 1: revenue by month.
-- Uses payment_date (when money moved), per the source profile: 29% of payments are
-- dated before their rental, so the rental date would put revenue in the wrong month.
select
    d.year,
    d.month,
    count(*)      as payments,
    sum(p.amount) as revenue
from {{ ref('fct_payment') }} as p
join {{ ref('dim_date') }} as d on d.date_key = p.date_key
group by d.year, d.month
order by d.year, d.month