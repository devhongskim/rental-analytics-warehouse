-- Business question 3: late-return rate by film rating.
-- Rating comes from the film version valid when each rental happened. Open rentals and
-- the 116 capped return dates are excluded, per the source profile.
select
    f.rating,
    count(*)                                          as returned_rentals,
    sum(case when r.is_late then 1 else 0 end)        as late_returns,
    round(100.0 * sum(case when r.is_late then 1 else 0 end) / count(*), 1) as late_pct
from {{ ref('fct_rental') }} as r
join {{ ref('dim_film') }} as f on f.film_key = r.film_key
where r.is_returned
  and not r.is_return_capped
group by f.rating
order by late_pct desc