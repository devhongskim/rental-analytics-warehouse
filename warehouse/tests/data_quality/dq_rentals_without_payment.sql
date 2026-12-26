{{ config(severity='warn') }}
-- Source profile: about 1.4% of rentals have no payment. Watched, not fixed.
select r.rental_id
from {{ ref('fct_rental') }} as r
where not exists (
    select 1 from {{ ref('fct_payment') }} as p where p.rental_id = r.rental_id
)