-- Fails (returns rows) when a channel uses its own churn rate below the thresholds, is pooled
-- above them, a non-'other' channel has fewer than min_n spine sellers, or the stored rate differs
-- from an independent recomputation (pooled: all linked rows; channel: the row's own counts).
with linked as (
    select * from {{ ref('int_seller_months') }} where is_funnel_linked
),

pooled as (
    select
        count(*) filter (where movement_type = 'churn') * 1.0
            / nullif(count(*) filter (where is_subscribed or movement_type = 'churn'), 0) as rate
    from linked
)

select f.channel, f.spine_sellers, f.churn_events, f.churn_source, f.monthly_churn_rate
from {{ ref('fct_channel_unit_economics') }} as f
cross join {{ ref('stg_assumptions__billing') }} as b
cross join pooled as p
where (f.churn_source = 'channel' and (f.spine_sellers < b.min_n or f.churn_events < b.min_churn_events))
   or (f.churn_source = 'pooled' and f.spine_sellers >= b.min_n and f.churn_events >= b.min_churn_events)
   or (f.channel <> 'other' and f.spine_sellers < b.min_n)
   or (f.churn_source = 'pooled' and abs(f.monthly_churn_rate - p.rate) > 1e-9)
   or (f.churn_source = 'channel'
       and abs(f.monthly_churn_rate - cast(f.churn_events as double) / f.seller_months_at_risk) > 1e-9)
