-- One row per (seller, month) from the seller's first delivered order to observation_end.
-- The single place that decides subscription, MRR and MRR movements; marts only aggregate it.
with billing as (
    select
        plan_fee_brl,
        commission_rate,
        churn_gap_months,
        observation_end,
        cast(observation_end + to_months(churn_gap_months) as date) as data_end
    from {{ ref('stg_assumptions__billing') }}
),

delivered_items as (
    select
        i.seller_id,
        o.purchase_month as month,
        i.order_id,
        i.price
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on i.order_id = o.order_id
    where o.is_delivered
),

activity as (
    select
        seller_id,
        month,
        cast(count(distinct order_id) as integer) as delivered_orders,
        cast(sum(price) as decimal(18, 2)) as gmv
    from delivered_items
    group by 1, 2
),

anchors as (
    select
        a.seller_id,
        min(a.month) as anchor_month
    from activity as a
    cross join billing as b
    group by a.seller_id, b.observation_end
    having min(a.month) <= b.observation_end
),

-- months anchor..data_end; data_end lets every churn dated <= observation_end see its whole gap
spine as (
    select
        a.seller_id,
        a.anchor_month,
        n as months_since_anchor,
        cast(a.anchor_month + to_months(n) as date) as month
    from anchors as a
    cross join billing as b
    cross join unnest(range(0, date_diff('month', a.anchor_month, b.data_end) + 1)) as t(n)
),

joined as (
    select
        s.*,
        coalesce(act.delivered_orders, 0) as delivered_orders,
        coalesce(act.gmv, cast(0 as decimal(18, 2))) as gmv,
        act.seller_id is not null as is_active
    from spine as s
    left join activity as act on s.seller_id = act.seller_id and s.month = act.month
),

-- gaps and islands: each active month opens a group; the inactive months after it form its run
grouped as (
    select
        *,
        sum(case when is_active then 1 else 0 end)
            over (partition by seller_id order by month) as grp
    from joined
),

runs as (
    select
        *,
        count(*) filter (where not is_active) over (partition by seller_id, grp) as inactive_run_len
    from grouped
),

priced as (
    select
        r.*,
        not (not r.is_active and r.inactive_run_len >= b.churn_gap_months) as is_subscribed,
        case
            when not (not r.is_active and r.inactive_run_len >= b.churn_gap_months)
                then cast(round(b.plan_fee_brl + cast(b.commission_rate as decimal(9, 4)) * r.gmv, 2) as decimal(18, 2))
            else cast(0 as decimal(18, 2))
        end as mrr
    from runs as r
    cross join billing as b
),

lagged as (
    select
        *,
        coalesce(lag(mrr) over (partition by seller_id order by month), cast(0 as decimal(18, 2))) as prev_mrr,
        coalesce(lag(is_subscribed) over (partition by seller_id order by month), false) as prev_subscribed
    from priced
),

final as (
    select
        l.seller_id || '-' || strftime(l.month, '%Y-%m') as seller_month_key,
        l.seller_id,
        l.month,
        l.anchor_month,
        cast(l.months_since_anchor as integer) as months_since_anchor,
        d.seller_id is not null as is_funnel_linked,
        m.origin,
        d.won_month as close_month,
        l.delivered_orders,
        l.gmv,
        l.is_active,
        l.is_subscribed,
        l.mrr,
        l.prev_mrr,
        l.mrr - l.prev_mrr as mrr_delta,
        case
            when l.month = l.anchor_month then 'new'
            when l.is_subscribed and not l.prev_subscribed then 'reactivation'
            when not l.is_subscribed and l.prev_subscribed then 'churn'
            when l.is_subscribed and l.mrr > l.prev_mrr then 'expansion'
            when l.is_subscribed and l.mrr < l.prev_mrr then 'contraction'
            else 'none'
        end as movement_type
    from lagged as l
    cross join billing as b
    left join {{ ref('stg_funnel__closed_deals') }} as d on l.seller_id = d.seller_id
    left join {{ ref('stg_funnel__mqls') }} as m on d.mql_id = m.mql_id
    where l.month <= b.observation_end
)

select * from final
