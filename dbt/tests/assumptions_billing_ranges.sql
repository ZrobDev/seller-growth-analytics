-- Returns offending rows: commission_rate in [0,1), gross_margin in (0,1], a non-negative fee and
-- positive thresholds (a zero churn gap would churn every seller).
select * from {{ ref('stg_assumptions__billing') }}
where not (commission_rate >= 0 and commission_rate < 1 and gross_margin > 0 and gross_margin <= 1
    and plan_fee_brl >= 0 and churn_gap_months >= 1 and min_n >= 1 and min_churn_events >= 1
    and first_sale_window_days >= 1 and retained_offset_months >= 1)
