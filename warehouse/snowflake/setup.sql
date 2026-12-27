-- Snowflake setup for the rental warehouse. Run once, in a Snowsight worksheet, as ACCOUNTADMIN.
-- Re-running it is safe: every statement uses IF NOT EXISTS.
use role accountadmin;

-- Compute: the smallest warehouse, which suspends after 60 idle seconds and wakes on demand.
create warehouse if not exists rental_wh
    warehouse_size = xsmall
    auto_suspend = 60
    auto_resume = true
    initially_suspended = true;

-- A spending limit: notify at 80% of 10 credits a month, suspend the warehouse at 100%.
create resource monitor if not exists rental_monitor
    with credit_quota = 10
    frequency = monthly
    start_timestamp = immediately
    triggers on 80 percent do notify
             on 100 percent do suspend;
alter warehouse rental_wh set resource_monitor = rental_monitor;

-- Storage: one database, a schema for raw loaded data and one for dbt's models.
create database if not exists rental_dw;
create schema if not exists rental_dw.raw;
create schema if not exists rental_dw.analytics;

-- A role with only what the pipeline needs.
create role if not exists transformer;
grant usage on warehouse rental_wh to role transformer;
grant usage on database rental_dw to role transformer;
grant usage, create table, create stage, create file format
    on schema rental_dw.raw to role transformer;
grant usage, create table, create view
    on schema rental_dw.analytics to role transformer;
grant role transformer to role sysadmin;   -- lets admins see what the pipeline creates

-- A service user for programs: no password, key-pair sign-in only.
create user if not exists pipeline_user
    type = service
    default_role = transformer
    default_warehouse = rental_wh;
grant role transformer to user pipeline_user;

-- Snowflake's default time zone is America/Los_Angeles. Pin UTC, same lesson as the
-- Phase 6 incident: timestamps turned into text must not depend on a setting.
alter user pipeline_user set timezone = 'UTC';

-- After generating the key pair (A3), attach the public key:
-- alter user pipeline_user set rsa_public_key = '<public key, without the BEGIN/END lines>';