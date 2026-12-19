-- Fails (returns a row) unless the mart is non-empty and reconciles to the linked rows of int_seller_months.
with src as (
    select count(distinct seller_id) as sellers, sum(mrr) as mrr, sum(gmv) as gmv
    from {{ ref('int_seller_months') }} where is_funnel_linked
),

mart as (
    select
        count(*) as n_rows,
        sum(cohort_sellers) filter (where months_since_anchor = 0) as sellers,
        sum(mrr) as mrr,
        sum(gmv) as gmv
    from {{ ref('fct_seller_cohorts') }}
)

select * from src cross join mart as m
where m.n_rows = 0
    or src.sellers is distinct from m.sellers
    or src.mrr is distinct from m.mrr
    or src.gmv is distinct from m.gmv
