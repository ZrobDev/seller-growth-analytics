-- Fails (returns rows) unless at month 0 every cohort seller is active and subscribed
-- and mrr_retention is 1 (NULL only when the cohort's month-0 mrr is 0).
select cohort_key from {{ ref('fct_seller_cohorts') }}
where months_since_anchor = 0
    and (
        subscribed_sellers <> cohort_sellers
        or active_sellers <> cohort_sellers
        or mrr_retention is distinct from (case when mrr = 0 then null else 1.0 end)
    )
