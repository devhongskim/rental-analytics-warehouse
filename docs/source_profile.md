# Source profile

Profiled against Pagila commit 6ea53f8 (Docker, port 5433), as originally loaded, before
any simulator runs. Counts in the live database change as the simulator runs.

| Table | Primary key | Rows | Has last_update | Change pattern | Date range |
|---|---|---|---|---|---|
| customer | customer_id | 999 | Yes | Changing | create_date: 2022-01-02 → 2026-05-29 |
| address | address_id | 1,003 | Yes | Changing | — |
| city | city_id | 600 | Yes | Reference | — |
| country | country_id | 109 | Yes | Reference | — |
| film | film_id | 1,000 | Yes | Changing | — |
| category | category_id | 16 | Yes | Reference | — |
| film_category | film_id + category_id | 2,367 | Yes | Reference | — |
| inventory | inventory_id | 4,581 | Yes | Changing | — |
| rental | rental_id | 51,805 | Yes | Changing | rental_date: 2022-02-14 → 2026-07-28<br>return_date: 2022-05-25 → 2026-07-28 |
| payment | payment_date + payment_id | 51,061 | No | Insert-only | payment_date: 2022-01-23 → 2026-07-28 |
| staff | staff_id | 1,500 | Yes | Changing | — |
| store | store_id | 500 | Yes | Changing | — |

## Keys
- **film_category:** composite key because it is a bridge table. One row per film-category
  pair. 2,367 rows for 1,000 films: 36 films have 1 category, 561 have 2, and 403 have 3.
  Joining film to category multiplies rows 2-3x, so the warehouse model must handle this to
  avoid double-counting revenue.
- **payment:** composite key because the table is partitioned by month, and Postgres requires
  the partition column (payment_date) in the primary key. payment_id alone is unique and is
  the business key.

## Extraction
- **payment has no last_update.** New payments are found by payment_id instead: it comes from
  a sequence, so a higher ID means a newer payment (append strategy). This relies on payments
  never being edited. It cannot see deleted (voided) payments.
- **How last_update is maintained.** Every table with last_update has a BEFORE UPDATE trigger
  (`last_updated`) that sets last_update = CURRENT_TIMESTAMP on every row change. Tested by
  updating customer 1's email: last_update changed to the current time without being set.
  Watermark extraction depends on this trigger and cannot see: deletes, intermediate changes
  between runs, changes made with triggers disabled, or changes in related tables (an address
  edited in place does not update the customer row). CURRENT_TIMESTAMP is the transaction's
  start time, so a long transaction can commit rows stamped earlier than the last extract.
  Phase 2 handles this with an overlap window.
- **Table groups.** Insert-only: payment. Changing: rental, customer, address, film,
  inventory, staff, store. Reference: category, film_category, city, country.
  rental looks insert-only but is not: return_date is updated on the same row when the film
  comes back, so it must be extracted by last_update, not by rental_id.

## Scale
- 500 stores and 1,500 staff, far larger than older Pagila versions (2 and 2).
- 2022 has 19,265 rentals, about double the ~9,000 in each of 2023-2025. Likely the original
  Sakila data plus newer generated data in the same year.

## Data quality
- **Payments dated before their rental.** 14,665 of 51,061 payments (29%) have payment_date
  earlier than their rental's rental_date, by 6 minutes up to 211 days. Not possible in a real
  business, so this is likely an artifact of the generated sample data. Decision: do not
  correct it in the pipeline (we cannot tell which date is wrong). Flag it with a
  warning-level data test in Phase 5, and use payment_date for revenue reporting.
- **Rentals with no payment.** 749 rentals (1.4%) have no payment, spread from 2022-08 to
  2026-07. Only 3 are still unreturned, so this is not "payment on return". Likely unbilled
  rentals. Flag with a warning-level test in Phase 5.
- **One rental with 6 payments.** rental_id 4591 (rented by customer 182) has 6 payments from
  6 different customers between 2022-04 and 2022-07. Only payment 31069 (customer 182, $3.99)
  belongs to it. The other 5 likely correspond to the 5 payments that had no rental_id in the
  original Sakila data and were assigned a placeholder rental in this version. Referential
  integrity holds (no orphan payments), but 5 payments point to the wrong rental, so customer
  revenue should use payment.customer_id rather than joining through rental.
- **Payment count reconciliation.** 51,805 rentals - 749 unpaid = 51,056 paid rentals, but
  there are 51,061 payments. The 5 extra all come from rental_id 4591 above.
- **Open rentals (no return_date): 241.** 58 are recent (2026) and still out, which is normal.
  183 are from 2022: 182 of them form a single batch dated 2022-02-14, three months before
  regular activity begins on 2022-05-24, and none were ever returned. This batch appears to
  be the original Sakila data's final day, shifted earlier in this version. In business terms
  these films have been out 4+ years. They must be excluded from rental-duration metrics.
- **Capped return dates.** 116 rentals have return_date = 2026-07-28 23:59:59, the last second
  of the dataset. Real return times vary to the microsecond, so these were likely capped at the
  data's end date by the generator. Their true return time is unknown, so days-out and late
  flags are unreliable for them. Flag them in Phase 5 and consider excluding them from
  rental-duration metrics, alongside the open rentals.
- **Contradicting active flags.** customer has two activity columns: activebool (boolean) and
  active (legacy integer). 43 customers (4.3%) disagree: 32 are activebool = true but
  active = 0, and 11 are activebool = false but active = 1. The correct column cannot be
  determined from the data. Decision: treat a customer as active only when both flags say
  so (activebool AND active = 1), the conservative choice. The simulator uses this rule and
  sets both flags on deactivation. dim_customer will expose one is_active column with the
  same rule, and a warning-level test in Phase 5 will report the disagreement count.  
- **One city holds 39% of customers.** 395 of ~1,019 customers live in San Juan Bautista
  Tuxtepec (Mexico); the next-largest city has 3. Found while checking revenue by city in
  Phase 4, where this city carried about $28,600 of revenue. Each of the 395 customers has a
  different address, but all 395 addresses point to the same city. Their customer IDs run
  from 425 to 999, concentrated in the range this Pagila version added beyond the original
  599 customers, so the likely cause is that its data generator assigned one city_id to most
  of the addresses it created. Any revenue-by-city analysis is distorted by this. Flag with a
  warning-level test in Phase 5 (for example, warn when one city holds more than 10% of
  customers).