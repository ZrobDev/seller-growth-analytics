with source as (

    select * from {{ source('olist_funnel', 'closed_deals') }}

),

renamed as (

    select
        mql_id,
        seller_id,
        sdr_id,
        sr_id,
        cast(won_date as timestamp) as won_at,
        business_segment,
        lead_type,
        lead_behaviour_profile,
        cast(has_company as boolean) as has_company,
        cast(has_gtin as boolean) as has_gtin,
        nullif(average_stock, 'unknown') as average_stock,
        business_type,
        cast(cast(declared_product_catalog_size as double) as integer) as declared_product_catalog_size,
        cast(declared_monthly_revenue as double) as declared_monthly_revenue
    from source

)

select
    mql_id,
    seller_id,
    sdr_id,
    sr_id,
    won_at,
    cast(date_trunc('month', won_at) as date) as won_month,
    business_segment,
    lead_type,
    lead_behaviour_profile,
    has_company,
    has_gtin,
    average_stock,
    business_type,
    declared_product_catalog_size,
    declared_monthly_revenue
from renamed
