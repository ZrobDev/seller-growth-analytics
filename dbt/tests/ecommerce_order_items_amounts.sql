-- Returns order lines with a non-positive price or negative freight.
select *
from {{ ref('stg_ecommerce__order_items') }}
where price <= 0 or freight_value < 0
