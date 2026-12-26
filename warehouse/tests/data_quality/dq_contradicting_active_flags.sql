{{ config(severity='warn') }}
-- Source profile: some customers have activebool and active disagreeing. The warehouse treats
-- them as inactive (both must agree); this warning keeps the count visible.
select customer_id, active_bool, active_legacy
from {{ ref('stg_customer') }}
where active_bool <> (active_legacy = 1)