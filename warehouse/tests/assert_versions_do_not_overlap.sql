-- Each version must end exactly where the next one starts: no gaps, no overlaps.
-- Checked for both Type 2 dimensions.
with customer_versions as (
    select 'dim_customer' as dim, customer_id as id, valid_from, valid_to,
           lead(valid_from) over (partition by customer_id order by valid_from) as next_from
    from {{ ref('dim_customer') }}
),
film_versions as (
    select 'dim_film' as dim, film_id as id, valid_from, valid_to,
           lead(valid_from) over (partition by film_id order by valid_from) as next_from
    from {{ ref('dim_film') }}
)
select * from customer_versions where next_from is not null and valid_to <> next_from
union all
select * from film_versions where next_from is not null and valid_to <> next_from