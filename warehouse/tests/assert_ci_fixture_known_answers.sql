{{ config(enabled=var('ci_fixture', false)) }}
-- Runs only in CI, after both fixture loads (dbt is called with --vars '{ci_fixture: true}').
-- Every row in the fixture was chosen by hand, so these answers are known exactly.
-- The test returns the name of every check that does not hold.
with checks as (
    select 'customer 1 has two versions' as check_name,
           (select count(*) from {{ ref('dim_customer') }} where customer_id = 1) = 2 as ok
    union all
    select 'customer 1 lived in Toronto before moving',
           (select city_name from {{ ref('dim_customer') }}
            where customer_id = 1 and not is_current) = 'Toronto'
    union all
    select 'customer 1 lives in Lima now',
           (select city_name from {{ ref('dim_customer') }}
            where customer_id = 1 and is_current) = 'Lima'
    union all
    select 'film 1 has two versions',
           (select count(*) from {{ ref('dim_film') }} where film_id = 1) = 2
    union all
    select 'rental 1 joined the old film price',
           (select f.rental_rate from {{ ref('fct_rental') }} as r
            join {{ ref('dim_film') }} as f on f.film_key = r.film_key
            where r.rental_id = 1) = 0.99
    union all
    select 'rental 6 joined the new film price',
           (select f.rental_rate from {{ ref('fct_rental') }} as r
            join {{ ref('dim_film') }} as f on f.film_key = r.film_key
            where r.rental_id = 6) = 2.99
    union all
    select 'seven rentals, one row each',
           (select count(*) from {{ ref('fct_rental') }}) = 7
    union all
    select 'rental 3 was updated to returned',
           (select is_returned from {{ ref('fct_rental') }} where rental_id = 3)
    union all
    select 'three rentals still out',
           (select count(*) from {{ ref('fct_rental') }} where not is_returned) = 3
    union all
    select 'two late returns',
           (select count(*) from {{ ref('fct_rental') }} where is_late) = 2
    union all
    select 'payment total is 18.93',
           (select sum(amount) from {{ ref('fct_payment') }}) = 18.93
    union all
    select 'customer 1 paid in Toronto at the time',
           (select sum(p.amount) from {{ ref('fct_payment') }} as p
            join {{ ref('dim_customer') }} as c on c.customer_key = p.customer_key
            where c.customer_id = 1 and c.city_name = 'Toronto') = 1.98
)

select check_name
from checks
where not coalesce(ok, false)