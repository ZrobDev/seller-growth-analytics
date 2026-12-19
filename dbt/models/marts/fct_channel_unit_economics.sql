-- One row per output channel: CAC, LTV and payback. Churn comes only from int_seller_months.
-- Real: MQLs, closed deals and activation. Modeled: spend, ARPA, churn events, at-risk months,
-- churn rate, CAC, LTV, LTV/CAC and payback (churn follows the modeled subscription).
with billing as (
    select gross_margin, min_n, min_churn_events from {{ ref('stg_assumptions__billing') }}
),

linked as (
    select * from {{ ref('int_seller_months') }} where is_funnel_linked
),

-- origins with too few spine sellers fold into 'other'
origin_map as (
    select
        o.origin,
        case when o.origin = 'other' or coalesce(s.n, 0) < b.min_n then 'other' else o.origin end as channel
    from (select distinct origin from {{ ref('stg_funnel__mqls') }}) as o
    left join (select origin, count(distinct seller_id) as n from linked group by 1) as s on o.origin = s.origin
    cross join billing as b
),

mqls as (
    select
        m.mql_id,
        m.origin,
        om.channel,
        c.cost_per_lead_brl,
        d.seller_id
    from {{ ref('stg_funnel__mqls') }} as m
    inner join origin_map as om on m.origin = om.origin
    left join {{ ref('stg_assumptions__channel_spend') }} as c on m.origin = c.channel
    left join {{ ref('stg_funnel__closed_deals') }} as d on m.mql_id = d.mql_id
),

delivered_sellers as (
    select distinct i.seller_id
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on i.order_id = o.order_id
    where o.is_delivered
),

funnel as (
    select
        m.channel,
        count(*) as mqls,
        sum(m.cost_per_lead_brl) as spend_brl,
        count(m.seller_id) as closed_deals,
        count(ds.seller_id) as activated_sellers
    from mqls as m
    left join delivered_sellers as ds on m.seller_id = ds.seller_id
    group by 1
),

spine as (
    select
        om.channel,
        count(distinct l.seller_id) as spine_sellers,
        count(*) filter (where l.is_subscribed or l.movement_type = 'churn') as seller_months_at_risk,
        count(*) filter (where l.movement_type = 'churn') as churn_events,
        avg(l.mrr) filter (where l.is_subscribed) as arpa_brl
    from linked as l
    inner join origin_map as om on l.origin = om.origin
    group by 1
),

pooled as (
    select
        count(*) filter (where movement_type = 'churn') * 1.0
            / nullif(count(*) filter (where is_subscribed or movement_type = 'churn'), 0) as rate
    from linked
),

rated as (
    select
        f.channel,
        f.mqls,
        f.spend_brl,
        f.closed_deals,
        f.activated_sellers,
        coalesce(s.spine_sellers, 0) as spine_sellers,
        coalesce(s.seller_months_at_risk, 0) as seller_months_at_risk,
        coalesce(s.churn_events, 0) as churn_events,
        cast(s.arpa_brl as decimal(18, 2)) as arpa_brl,
        case
            when coalesce(s.spine_sellers, 0) >= b.min_n and coalesce(s.churn_events, 0) >= b.min_churn_events
                then cast(s.churn_events as double) / s.seller_months_at_risk
            else cast(p.rate as double)
        end as monthly_churn_rate,
        case
            when coalesce(s.spine_sellers, 0) >= b.min_n and coalesce(s.churn_events, 0) >= b.min_churn_events
                then 'channel'
            else 'pooled'
        end as churn_source,
        b.gross_margin
    from funnel as f
    left join spine as s on f.channel = s.channel
    cross join pooled as p
    cross join billing as b
),

cac as (
    select *, cast(spend_brl as double) / nullif(activated_sellers, 0) as cac_brl from rated
),

ltv as (
    select *, cast(arpa_brl as double) * gross_margin / nullif(monthly_churn_rate, 0) as ltv_brl from cac
)

select
    channel,
    mqls,
    spend_brl,
    closed_deals,
    activated_sellers,
    spine_sellers,
    seller_months_at_risk,
    churn_events,
    arpa_brl,
    monthly_churn_rate,
    churn_source,
    cac_brl,
    ltv_brl,
    ltv_brl / nullif(cac_brl, 0) as ltv_to_cac,
    cac_brl / nullif(cast(arpa_brl as double) * gross_margin, 0) as payback_months
from ltv
