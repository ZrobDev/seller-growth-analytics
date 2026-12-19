-- Fails (returns rows) when a movement column has the wrong sign.
select *
from {{ ref('fct_mrr_movements') }}
where new_mrr < 0 or expansion_mrr < 0 or reactivation_mrr < 0
    or contraction_mrr > 0 or churned_mrr > 0
