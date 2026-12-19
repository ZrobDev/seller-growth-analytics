-- Fails (returns a row) unless fct_funnel is non-empty and its totals equal an independent
-- recomputation from staging and int_seller_months.
with b as (
    select
        first_sale_window_days as w,
        retained_offset_months as r,
        observation_end,
        cast(last_day(observation_end + to_months(churn_gap_months)) as date) as data_end
    from {{ ref('stg_assumptions__billing') }}
),

first_order as (
    select i.seller_id, cast(min(o.purchased_at) as date) as d
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on o.order_id = i.order_id
    where o.is_delivered
    group by 1
),

x as (
    select
        cast(c.won_at as date) as won_d,
        c.won_month,
        c.seller_id,
        b.*
    from {{ ref('stg_funnel__closed_deals') }} as c
    cross join b
),

exp as (
    select
        (select count(*) from {{ ref('stg_funnel__mqls') }}) as mqls,
        count(*) as closed_deals,
        count(*) filter (where won_d + w <= data_end) as eligible,
        count(*) filter (
            where won_d + w <= data_end
            and exists (select 1 from first_order f where f.seller_id = x.seller_id and f.d between won_d and won_d + w)
        ) as first_sale,
        count(*) filter (where won_d + w <= data_end and won_month + to_months(r) <= observation_end) as ret_eligible,
        count(*) filter (
            where won_d + w <= data_end and won_month + to_months(r) <= observation_end
            and exists (select 1 from first_order f where f.seller_id = x.seller_id and f.d between won_d and won_d + w)
            and exists (
                select 1 from {{ ref('int_seller_months') }} as s
                where s.seller_id = x.seller_id and s.month = won_month + to_months(r) and s.is_subscribed
            )
        ) as retained
    from x
),

got as (
    select
        count(*) as n,
        sum(mqls) as mqls,
        sum(closed_deals) as closed_deals,
        sum(first_sale_eligible_deals) as eligible,
        sum(first_sale_deals) as first_sale,
        sum(retained_eligible_deals) as ret_eligible,
        sum(retained_deals) as retained
    from {{ ref('fct_funnel') }}
)

select got.n, got.first_sale, exp.first_sale
from got
cross join exp
where got.n = 0
    or got.mqls is distinct from exp.mqls
    or got.closed_deals is distinct from exp.closed_deals
    or got.eligible is distinct from exp.eligible
    or got.first_sale is distinct from exp.first_sale
    or got.ret_eligible is distinct from exp.ret_eligible
    or got.retained is distinct from exp.retained
