-- Fails (returns rows) when month-over-month change in total mrr differs from the sum of mrr_delta,
-- or when a 'none' row moves mrr. Totals come straight from the mrr column.
with monthly as (
    select month, sum(mrr) as total_mrr, sum(mrr_delta) as total_delta
    from {{ ref('int_seller_months') }}
    group by month
),

checked as (
    select
        month,
        total_mrr - coalesce(lag(total_mrr) over (order by month), 0) as total_change,
        total_delta
    from monthly
)

select 'month_total' as failure, cast(month as varchar) as detail
from checked
where total_change <> total_delta

union all

select 'none_moves_mrr', seller_month_key
from {{ ref('int_seller_months') }}
where movement_type = 'none' and mrr_delta <> 0
