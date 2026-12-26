{{ config(severity='warn') }}
-- Source profile: 29% of payments are dated before their rental. Not fixed (we cannot tell
-- which date is wrong), but watched: a warning shows the count on every build.
select p.payment_id, p.payment_date, r.rental_date
from {{ ref('fct_payment') }} as p
join {{ ref('fct_rental') }} as r on r.rental_id = p.rental_id
where p.payment_date < r.rental_date