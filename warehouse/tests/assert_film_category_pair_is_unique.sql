-- A test passes when it returns zero rows.
-- Fails if any film-category pair appears more than once after deduplication.
select film_id, category_id, count(*) as copies
from {{ ref('stg_film_category') }}
group by film_id, category_id
having count(*) > 1