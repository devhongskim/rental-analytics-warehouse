-- One row per film-category pair. weight = 1 / (number of categories for the film), so a
-- film's weights add up to 1 and weighted category totals add up to overall totals.
select
    fc.film_id,
    fc.category_id,
    c.category_name,
    1.0 / count(*) over (partition by fc.film_id) as weight
from {{ ref('stg_film_category') }} as fc
join {{ ref('stg_category') }} as c on c.category_id = fc.category_id