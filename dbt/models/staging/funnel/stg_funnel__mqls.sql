with source as (

    select * from {{ source('olist_funnel', 'marketing_qualified_leads') }}

),

renamed as (

    select
        mql_id,
        cast(first_contact_date as date) as first_contact_date,
        landing_page_id,
        coalesce(origin, 'unknown') as origin
    from source

)

select
    mql_id,
    first_contact_date,
    cast(date_trunc('month', first_contact_date) as date) as first_contact_month,
    landing_page_id,
    origin
from renamed
