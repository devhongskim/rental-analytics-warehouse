-- Payment amounts are never negative. Refunds would be a separate, explicit record.
select payment_id, amount
from {{ ref('fct_payment') }}
where amount < 0