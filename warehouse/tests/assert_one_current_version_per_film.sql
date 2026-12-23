-- Every film must have exactly one current version.
select film_id, count(*) as current_versions
from {{ ref('dim_film') }}
where is_current
group by film_id
having count(*) <> 1