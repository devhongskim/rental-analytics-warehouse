{{ config(severity='warn') }}
-- Source profile: 116 return dates were capped at the dataset's last second. Their true
-- return time is unknown; fct_rental flags them with is_return_capped.
select rental_id, return_date
from {{ ref('fct_rental') }}
where is_return_capped