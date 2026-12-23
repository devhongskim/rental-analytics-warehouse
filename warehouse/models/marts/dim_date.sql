-- One row per calendar day. The end date in date_spine is excluded, so this covers
-- 2022-01-01 through 2027-12-31.
with days as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2022-01-01' as date)",
        end_date="cast('2028-01-01' as date)"
    ) }}
)

select
    cast(extract(year from date_day) * 10000
       + extract(month from date_day) * 100
       + extract(day from date_day) as integer)   as date_key,
    cast(date_day as date)                         as date_day,
    cast(extract(year from date_day) as integer)    as year,
    cast(extract(quarter from date_day) as integer) as quarter,
    cast(extract(month from date_day) as integer)   as month,
    cast(extract(dow from date_day) as integer)     as day_of_week,   -- 0 = Sunday
    extract(dow from date_day) in (0, 6)            as is_weekend
from days