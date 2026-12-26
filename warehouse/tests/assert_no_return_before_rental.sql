-- A film cannot come back before it went out.
select rental_id, rental_date, return_date
from {{ ref('fct_rental') }}
where return_date < rental_date