-- One row per (cohort_month, months_since_anchor) for funnel-linked sellers; aggregates int_seller_months only.
with linked as (
    select * from {{ ref('int_seller_months') }} where is_funnel_linked
),

cohort_sizes as (
    select anchor_month, count(distinct seller_id) as cohort_sellers
    from linked
    group by 1
),

cells as (
    select
        anchor_month as cohort_month,
        months_since_anchor,
        count(*) filter (where is_subscribed) as subscribed_sellers,
        count(*) filter (where is_active) as active_sellers,
        sum(mrr) as mrr,
        sum(gmv) as gmv
    from linked
    group by 1, 2
),

final as (
    select
        c.cohort_month,
        c.months_since_anchor,
        s.cohort_sellers,
        c.subscribed_sellers,
        c.active_sellers,
        c.subscribed_sellers::double / s.cohort_sellers as retention_rate,
        c.active_sellers::double / s.cohort_sellers as active_rate,
        c.mrr,
        c.gmv,
        c.mrr::double / nullif(first_value(c.mrr) over (partition by c.cohort_month order by c.months_since_anchor), 0) as mrr_retention,
        strftime(c.cohort_month, '%Y-%m') || '-' || c.months_since_anchor as cohort_key
    from cells as c
    inner join cohort_sizes as s on c.cohort_month = s.anchor_month
)

select * from final
