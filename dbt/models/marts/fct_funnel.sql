-- One row per (mql_month, origin). Funnel behaviour is real; windows come from billing assumptions.
with billing as (
    select
        first_sale_window_days,
        retained_offset_months,
        observation_end,
        cast(last_day(observation_end + to_months(churn_gap_months)) as date) as data_end
    from {{ ref('stg_assumptions__billing') }}
),

first_orders as (
    select
        i.seller_id,
        min(o.purchased_at) as first_order_at
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on i.order_id = o.order_id
    where o.is_delivered
    group by 1
),

deals as (
    select
        m.first_contact_month as mql_month,
        m.origin,
        d.mql_id is not null as is_closed,
        coalesce(cast(d.won_at as date) + b.first_sale_window_days <= b.data_end, false) as is_eligible,
        coalesce(
            cast(d.won_at as date) + b.first_sale_window_days <= b.data_end
            and cast(f.first_order_at as date) between cast(d.won_at as date)
                and cast(d.won_at as date) + b.first_sale_window_days,
            false
        ) as is_first_sale,
        coalesce(
            cast(d.won_at as date) + b.first_sale_window_days <= b.data_end
            and d.won_month + to_months(b.retained_offset_months) <= b.observation_end,
            false
        ) as is_retained_eligible,
        s.is_subscribed as is_subscribed_at_offset
    from {{ ref('stg_funnel__mqls') }} as m
    cross join billing as b
    left join {{ ref('stg_funnel__closed_deals') }} as d on m.mql_id = d.mql_id
    left join first_orders as f on d.seller_id = f.seller_id
    left join {{ ref('int_seller_months') }} as s
        on d.seller_id = s.seller_id
        and s.month = d.won_month + to_months(b.retained_offset_months)
),

agg as (
    select
        mql_month,
        origin,
        cast(count(*) as integer) as mqls,
        cast(count(*) filter (where is_closed) as integer) as closed_deals,
        cast(count(*) filter (where is_eligible) as integer) as first_sale_eligible_deals,
        cast(count(*) filter (where is_first_sale) as integer) as first_sale_deals,
        cast(count(*) filter (where is_retained_eligible) as integer) as retained_eligible_deals,
        cast(count(*) filter (where is_retained_eligible and is_first_sale and coalesce(is_subscribed_at_offset, false)) as integer) as retained_deals
    from deals
    group by 1, 2
)

select
    mql_month,
    origin,
    mqls,
    closed_deals,
    first_sale_eligible_deals,
    first_sale_deals,
    retained_eligible_deals,
    retained_deals,
    cast(closed_deals / nullif(mqls, 0) as double) as close_rate,
    cast(first_sale_deals / nullif(first_sale_eligible_deals, 0) as double) as first_sale_rate,
    cast(retained_deals / nullif(retained_eligible_deals, 0) as double) as retained_rate,
    strftime(mql_month, '%Y-%m') || '-' || origin as funnel_key
from agg
