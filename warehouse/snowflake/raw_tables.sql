-- Raw tables: one per landing folder, columns as extract_load writes them.
-- The loader runs this file on every run; IF NOT EXISTS makes that safe.
create file format if not exists raw.parquet_format
    type = parquet
    use_logical_type = true;   -- read Parquet timestamps and decimals as real types

create stage if not exists raw.landing_stage
    file_format = raw.parquet_format;

create table if not exists raw.customer (
    customer_id integer, store_id integer, first_name varchar, last_name varchar,
    email varchar, address_id integer, activebool boolean, create_date date,
    last_update timestamp_tz, active integer,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.address (
    address_id integer, address varchar, address2 varchar, district varchar,
    city_id integer, postal_code varchar, phone varchar, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.city (
    city_id integer, city varchar, country_id integer, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.country (
    country_id integer, country varchar, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.film (
    film_id integer, title varchar, description varchar, release_year integer,
    language_id integer, original_language_id integer, rental_duration integer,
    rental_rate number(4, 2), length integer, replacement_cost number(5, 2),
    rating varchar, special_features array, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.category (
    category_id integer, name varchar, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.film_category (
    film_id integer, category_id integer, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.inventory (
    inventory_id integer, film_id integer, store_id integer, last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.rental (
    rental_id integer, rental_date timestamp_tz, inventory_id integer,
    customer_id integer, return_date timestamp_tz, staff_id integer,
    last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.payment (
    payment_id integer, customer_id integer, staff_id integer, rental_id integer,
    amount number(12, 2), payment_date timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.staff (
    staff_id integer, first_name varchar, last_name varchar, address_id integer,
    email varchar, store_id integer, active boolean, username varchar,
    last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.store (
    store_id integer, manager_staff_id integer, address_id integer,
    last_update timestamp_tz,
    _load_id varchar, _extracted_at timestamp_tz);

create table if not exists raw.load_audit (
    load_id varchar, table_name varchar, strategy varchar,
    watermark_from varchar, watermark_to varchar,
    rows_extracted integer, source_row_count integer,
    source_amount_total number(12, 2), extracted_at timestamp_tz);