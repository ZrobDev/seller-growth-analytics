-- Modeled billing inputs (assumptions/billing.yml), typed. One row.
select
    cast(plan_fee_brl as decimal(18, 2)) as plan_fee_brl,
    cast(commission_rate as double) as commission_rate,
    cast(gross_margin as double) as gross_margin,
    cast(churn_gap_months as integer) as churn_gap_months,
    cast(observation_end as date) as observation_end,
    cast(min_n as integer) as min_n,
    cast(min_churn_events as integer) as min_churn_events,
    cast(first_sale_window_days as integer) as first_sale_window_days,
    cast(retained_offset_months as integer) as retained_offset_months
from {{ source('assumptions', 'assumption_billing') }}
