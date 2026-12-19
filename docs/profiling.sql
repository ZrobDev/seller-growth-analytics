-- Decision queries over the full raw load, run by the main session after `sga load`, one
-- statement at a time (split on semicolons, so comments hold none).
-- Results are recorded as aggregates only (counts, rates), never rows: see docs/profiling.md.
-- Raw is all VARCHAR, so every column is cast here.

-- Q1. Orders per purchase month, all statuses and delivered. Picks the last complete month.
select
    strftime(date_trunc('month', order_purchase_timestamp::timestamp), '%Y-%m') as month,
    count(*) as orders,
    count(*) filter (where order_status = 'delivered') as delivered
from raw.orders
group by 1
order by 1;

-- Q2. Match rate: closed-deal sellers found among order-item sellers, both directions.
with deals as (select distinct seller_id from raw.closed_deals where seller_id is not null),
items as (select distinct seller_id from raw.order_items),
counts as (
    select
        (select count(*) from deals) as closed_deal_sellers,
        (select count(*) from items) as order_sellers,
        (select count(*) from deals join items using (seller_id)) as linked_sellers
)
select
    *,
    round(linked_sellers / closed_deal_sellers, 4) as share_of_deals_linked,
    round(linked_sellers / order_sellers, 4) as share_of_order_sellers_linked
from counts;

-- Q3. Deal closes per month and per channel (MQL origin).
select
    strftime(date_trunc('month', cd.won_date::timestamp), '%Y-%m') as close_month,
    count(*) as deals
from raw.closed_deals cd
group by 1
order by 1;

select
    coalesce(nullif(m.origin, ''), 'unknown') as origin,
    count(distinct m.mql_id) as mqls,
    count(distinct cd.mql_id) as closed_deals
from raw.marketing_qualified_leads m
left join raw.closed_deals cd using (mql_id)
group by 1
order by closed_deals desc;

-- Q4. Per channel: linked sellers, seller-months at risk, churn events.
-- Churn = 3 consecutive months with no delivered order, dated to the first of them, a later
-- delivered order is a reactivation. Billing anchor for linked sellers = close month.
-- Exposure (at risk) = subscribed months up to observation_end, the churn month included.
-- `obs_end` is the last complete month (from Q1) minus 3, set it below before running.
with params as (select 2018 * 12 + (5 - 1) as obs_end),   -- 2018-05, from Q1: last complete 2018-08
linked as (
    select
        cd.seller_id,
        coalesce(nullif(m.origin, ''), 'unknown') as origin,
        year(cd.won_date::timestamp) * 12 + month(cd.won_date::timestamp) - 1 as anchor
    from raw.closed_deals cd
    join raw.marketing_qualified_leads m using (mql_id)
    where cd.seller_id in (select seller_id from raw.order_items)
),
active as (
    select distinct
        i.seller_id,
        year(o.order_purchase_timestamp::timestamp) * 12
            + month(o.order_purchase_timestamp::timestamp) - 1 as m
    from raw.order_items i
    join raw.orders o using (order_id)
    where o.order_status = 'delivered'
),
seq as (  -- the month before the anchor acts as a virtual last-active month
    select l.seller_id, l.anchor - 1 as m from linked l
    union
    select a.seller_id, a.m from active a join linked l using (seller_id) where a.m >= l.anchor
),
gaps as (
    select seller_id, m as prev, lead(m) over (partition by seller_id order by m) as nxt
    from seq
),
events as (
    select
        g.seller_id,
        g.prev + 1 as churn_m,
        coalesce(g.nxt, p.obs_end + 1) as end_m   -- first month no longer churned (exclusive)
    from gaps g, params p
    where g.prev + 1 <= p.obs_end
      -- churn_m <= obs_end = last complete - 3, so its three empty months are all observed
      and (g.nxt is null or g.nxt - g.prev - 1 >= 3)
),
per_seller as (
    select
        l.seller_id,
        l.origin,
        greatest(p.obs_end - l.anchor + 1, 0) as months_in_window,
        count(e.churn_m) as churns,
        coalesce(sum(least(e.end_m, p.obs_end + 1) - e.churn_m - 1), 0) as churned_months
    from linked l
    cross join params p
    left join events e using (seller_id)
    group by all
)
select
    origin,
    count(*) as linked_sellers,
    count(*) filter (where months_in_window > 0) as sellers_in_window,
    sum(months_in_window - churned_months) as seller_months_at_risk,
    sum(churns) as churn_events
from per_seller
group by 1
order by linked_sellers desc;

-- Q5. Linked sellers in the window with no delivered order in close month .. close month + 2.
-- Their churn is dated to the close month. Written independently of Q4 as a cross-check.
with l as (
    select cd.seller_id, date_trunc('month', cd.won_date::timestamp) as anchor
    from raw.closed_deals cd
    where cd.seller_id in (select seller_id from raw.order_items)
      and date_trunc('month', cd.won_date::timestamp) <= date '2018-05-01'
)
select
    count(*) as in_window,
    count(*) filter (where not exists (
        select 1
        from raw.order_items i
        join raw.orders o using (order_id)
        where i.seller_id = l.seller_id
          and o.order_status = 'delivered'
          and date_trunc('month', o.order_purchase_timestamp::timestamp)
              between l.anchor and l.anchor + interval 2 month
    )) as no_sale_first_3_months
from l;

-- Q6. MQL origin: NULL vs literal 'unknown'.
select origin is null as is_null, origin = 'unknown' as is_unknown_literal, count(*) as mqls
from raw.marketing_qualified_leads
group by all
order by all;

-- Q7. Churn under the owner-approved anchor (first delivered order month, every seller), from
-- raw tables, independent of int_seller_months. Cross-checks the spine's churn count and the
-- per-channel counts for min_n. Churn = 3+ consecutive inactive months, dated to the first,
-- counted only when dated <= observation_end (2018-05), with activity observed to 2018-08.
with params as (select 2018 * 12 + (5 - 1) as obs_end, 2018 * 12 + (8 - 1) as data_end),
active as (
    select distinct
        i.seller_id,
        year(o.order_purchase_timestamp::timestamp) * 12
            + month(o.order_purchase_timestamp::timestamp) - 1 as m
    from raw.order_items i
    join raw.orders o using (order_id)
    where o.order_status = 'delivered'
),
gaps as (
    select seller_id, m as prev, lead(m) over (partition by seller_id order by m) as nxt
    from active
),
anchors as (select seller_id, min(m) as anchor from active group by 1),
events as (
    select g.seller_id, g.prev + 1 as churn_m
    from gaps g, params p
    where g.prev + 1 <= p.obs_end
      and (g.nxt is null or g.nxt - g.prev - 1 >= 3)
),
linked as (
    select cd.seller_id, coalesce(m.origin, 'unknown') as origin
    from raw.closed_deals cd
    join raw.marketing_qualified_leads m using (mql_id)
)
select
    coalesce(l.origin, '(not linked)') as origin,
    count(*) as sellers_anchored_by_obs_end,
    sum((select count(*) from events e where e.seller_id = a.seller_id)) as churn_events
from anchors a
cross join params p
left join linked l using (seller_id)
where a.anchor <= p.obs_end
group by 1
order by 2 desc;
