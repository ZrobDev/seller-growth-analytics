with source as (

    select * from {{ source('olist_ecommerce', 'orders') }}

),

renamed as (

    select
        order_id,
        customer_id,
        order_status,
        cast(order_purchase_timestamp as timestamp) as purchased_at,
        cast(date_trunc('month', cast(order_purchase_timestamp as timestamp)) as date) as purchase_month,
        cast(order_approved_at as timestamp) as approved_at,
        cast(order_delivered_carrier_date as timestamp) as delivered_carrier_at,
        cast(order_delivered_customer_date as timestamp) as delivered_customer_at,
        cast(order_estimated_delivery_date as timestamp) as estimated_delivery_at,
        order_status = 'delivered' as is_delivered
    from source

)

select * from renamed
