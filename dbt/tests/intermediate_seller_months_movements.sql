-- Fails (returns rows) on any movement or subscription inconsistency in the spine.
with s as (
    select * from {{ ref('int_seller_months') }}
),

billing as (
    select plan_fee_brl from {{ ref('stg_assumptions__billing') }}
)

select 'new_not_once_at_anchor' as failure, seller_id as detail
from s
group by seller_id, anchor_month
having count(*) filter (where movement_type = 'new') <> 1
    or count(*) filter (where movement_type = 'new' and month = anchor_month) <> 1

union all

select 'churn_mrr', seller_month_key
from s
where movement_type = 'churn' and not (mrr = 0 and prev_mrr > 0)

union all

select 'subscribed_below_fee', s.seller_month_key
from s
cross join billing as b
where s.is_subscribed and s.mrr < b.plan_fee_brl

union all

select 'unsubscribed_mrr', seller_month_key
from s
where not is_subscribed and mrr <> 0

union all

select 'direction_' || movement_type, seller_month_key
from s
where (movement_type in ('new', 'reactivation', 'expansion') and mrr_delta <= 0)
    or (movement_type in ('contraction', 'churn') and mrr_delta >= 0)
    or (movement_type in ('new', 'reactivation') and prev_mrr <> 0)
    or (movement_type = 'none' and mrr_delta <> 0)

union all

select 'mrr_recompute', s.seller_month_key
from s
cross join {{ ref('stg_assumptions__billing') }} as b
where s.mrr is distinct from case
    when s.is_subscribed
        then cast(round(b.plan_fee_brl + cast(b.commission_rate as decimal(9, 4)) * s.gmv, 2) as decimal(18, 2))
    else cast(0 as decimal(18, 2))
end
