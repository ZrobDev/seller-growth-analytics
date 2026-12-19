-- Fails (returns a row) unless spine gmv equals delivered item revenue up to observation_end.
with spine as (
    select sum(gmv) as gmv from {{ ref('int_seller_months') }}
),

source as (
    select sum(i.price) as gmv
    from {{ ref('stg_ecommerce__order_items') }} as i
    inner join {{ ref('stg_ecommerce__orders') }} as o on i.order_id = o.order_id
    cross join {{ ref('stg_assumptions__billing') }} as b
    where o.is_delivered and o.purchase_month <= b.observation_end
)

select spine.gmv as spine_gmv, source.gmv as source_gmv
from spine
cross join source
where spine.gmv is distinct from source.gmv
