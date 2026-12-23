# Model design

## Fact tables
| Fact | Grain (what one row is) | Measures |
|---|---|---|
| fct_rental | One row per rental | days_out, is_returned, is_late |
| fct_payment | One row per payment | amount |

## Dimensions
| Dimension | Natural key | Main attributes | History | Why |
|---|---|---|---|---|
| dim_date | date | year, quarter, month, day of week, weekend flag | n/a | Fixed calendar |
| dim_customer | customer_id | name, email, is_active, city, country | Type 2 (dbt snapshot) | Customers move; revenue by the city they lived in at the time needs history |
| dim_film | film_id | title, rating, rental_rate, rental_duration, length | Type 2 (built from landed versions) | Prices change; a past rental should show the price at that time |
| dim_store | store_id | address, city, country, manager | Type 1 (overwrite) | Rarely changes; history not needed |
| dim_staff | staff_id | name, email, is_active, store | Type 1 (overwrite) | History not needed for current questions |

## Bus matrix
| Fact | dim_date | dim_customer | dim_film | dim_store | dim_staff |
|---|---|---|---|---|---|
| fct_rental | Yes | Yes | Yes | Yes | Yes |
| fct_payment | Yes | Yes | Through its rental | Yes | Yes |

## Film categories
Films have 1 to 3 categories (36 have 1, 561 have 2, 403 have 3), so category cannot be a
single column on dim_film without picking one arbitrarily. Decision: a bridge table,
bridge_film_category, with one row per film-category pair and a weight of 1 / (number of
categories for that film). Revenue by category can then be reported two ways: counting each
film fully in every category (category totals add up to more than total revenue, and must be
labeled that way), or weighted (category totals add up exactly to total revenue).

## Business questions the model must answer
1. Revenue by month.
2. Revenue by the city each customer lived in when they rented, compared with their city today.
   This needs history, and is the proof that Type 2 works.
3. Late-return rate by film rating.

## Rules carried over from the source profile
- A customer is active only when both flags agree: activebool AND active = 1.
- Customer revenue uses payment.customer_id directly, not a join through rental (rental 4591
  has 5 payments that belong to other customers).
- Rental-duration metrics exclude open rentals and the 116 capped return dates.
- Revenue by month uses payment_date (29% of payments are dated before their rental).