-- Fails (returns rows) for any month where mart gmv differs from delivered item revenue
-- up to observation_end. A month absent on one side counts as 0 (a spine month can have no sales).
with mart as (
    select month, gmv from {{ ref('fct_mrr_movements') }}
),

source as (
    select o.purchase_month as month, sum(i.price) as gmv
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on i.order_id = o.order_id
    cross join {{ ref('stg_assumptions__billing') }} as b
    where o.is_delivered and o.purchase_month <= b.observation_end
    group by o.purchase_month
)

select coalesce(mart.month, source.month) as month, mart.gmv as mart_gmv, source.gmv as source_gmv
from mart
full outer join source on mart.month = source.month
where coalesce(mart.gmv, 0) <> coalesce(source.gmv, 0)
