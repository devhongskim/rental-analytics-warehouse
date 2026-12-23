-- A film's category weights must add up to 1, so weighted totals are never inflated.
select film_id, sum(weight) as total_weight
from {{ ref('bridge_film_category') }}
group by film_id
having abs(sum(weight) - 1) > 0.0001