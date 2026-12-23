-- The most common fact-table bug is a join that drops rows (no matching version) or
-- multiplies them (two matching versions). Either way the counts stop matching staging.
select 'fct_rental' as fact, f.n as fact_rows, s.n as staging_rows
from (select count(*) as n from {{ ref('fct_rental') }}) as f,
     (select count(*) as n from {{ ref('stg_rental') }}) as s
where f.n <> s.n
union all
select 'fct_payment', f.n, s.n
from (select count(*) as n from {{ ref('fct_payment') }}) as f,
     (select count(*) as n from {{ ref('stg_payment') }}) as s
where f.n <> s.n