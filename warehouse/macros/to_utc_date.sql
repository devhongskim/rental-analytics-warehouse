{#
  The calendar date of a timestamp in UTC. Written once per database because each one
  spells time zone conversion differently. Without it, the date would follow the time zone
  of whatever computer runs dbt.
#}
{% macro to_utc_date(column) %}
    {{ return(adapter.dispatch('to_utc_date')(column)) }}
{% endmacro %}

{% macro default__to_utc_date(column) %}
    cast({{ column }} at time zone 'UTC' as date)
{% endmacro %}

{% macro duckdb__to_utc_date(column) %}
    cast(timezone('UTC', {{ column }}) as date)
{% endmacro %}

{% macro snowflake__to_utc_date(column) %}
    to_date(convert_timezone('UTC', {{ column }}))
{% endmacro %}