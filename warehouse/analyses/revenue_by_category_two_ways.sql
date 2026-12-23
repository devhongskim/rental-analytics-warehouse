-- Revenue by film category, two ways, using the bridge table.
-- full_credit counts each payment fully in every category of its film, so the column adds
-- up to more than total revenue. weighted splits each payment by the bridge weight, so the
-- column adds up exactly to total revenue.
select
    b.category_name,
    sum(p.amount)            as revenue_full_credit,
    sum(p.amount * b.weight) as revenue_weighted
from {{ ref('fct_payment') }} as p
join {{ ref('fct_rental') }} as r on r.rental_id = p.rental_id
join {{ ref('dim_film') }} as f   on f.film_key = r.film_key
join {{ ref('bridge_film_category') }} as b on b.film_id = f.film_id
group by b.category_name
order by revenue_weighted desc