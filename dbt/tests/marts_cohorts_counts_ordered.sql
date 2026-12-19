-- Fails (returns rows) unless active <= subscribed <= cohort size.
select cohort_key from {{ ref('fct_seller_cohorts') }}
where subscribed_sellers > cohort_sellers or active_sellers > subscribed_sellers
