-- Fails (returns rows) unless the MRR bridge closes in every month and against the spine.
with spine as (
    select month, sum(mrr) as spine_ending from {{ ref('int_seller_months') }} group by month
),

m as (
    select
        f.*,
        s.spine_ending,
        coalesce(lag(f.ending_mrr) over (order by f.month), 0) as prev_ending
    from {{ ref('fct_mrr_movements') }} as f
    full outer join spine as s on f.month = s.month
)

select *
from m
where month is null
    or starting_mrr + new_mrr + expansion_mrr + contraction_mrr + churned_mrr + reactivation_mrr
        is distinct from ending_mrr
    or ending_mrr is distinct from spine_ending
    or starting_mrr is distinct from prev_ending
