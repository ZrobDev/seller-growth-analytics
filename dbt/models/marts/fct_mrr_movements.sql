-- One row per month: pure aggregation of int_seller_months, no movement logic of its own.
with agg as (
    select
        month,
        sum(prev_mrr) as starting_mrr,
        coalesce(sum(mrr_delta) filter (where movement_type = 'new'), 0) as new_mrr,
        coalesce(sum(mrr_delta) filter (where movement_type = 'expansion'), 0) as expansion_mrr,
        coalesce(sum(mrr_delta) filter (where movement_type = 'contraction'), 0) as contraction_mrr,
        coalesce(sum(mrr_delta) filter (where movement_type = 'churn'), 0) as churned_mrr,
        coalesce(sum(mrr_delta) filter (where movement_type = 'reactivation'), 0) as reactivation_mrr,
        sum(mrr) as ending_mrr,
        count(*) filter (where is_subscribed) as subscribed_sellers,
        count(*) filter (where movement_type = 'new') as new_sellers,
        count(*) filter (where movement_type = 'churn') as churned_sellers,
        count(*) filter (where movement_type = 'reactivation') as reactivated_sellers,
        count(*) filter (where movement_type = 'churn' and is_funnel_linked) as churned_sellers_linked,
        sum(gmv) as gmv
    from {{ ref('int_seller_months') }}
    group by month
)

select
    month,
    starting_mrr,
    new_mrr,
    expansion_mrr,
    contraction_mrr,
    churned_mrr,
    reactivation_mrr,
    ending_mrr,
    ending_mrr * 12 as arr,
    subscribed_sellers,
    new_sellers,
    churned_sellers,
    reactivated_sellers,
    churned_sellers_linked,
    gmv,
    case
        when starting_mrr = 0 then null
        else cast(starting_mrr + expansion_mrr + contraction_mrr + churned_mrr as double) / starting_mrr
    end as nrr
from agg
