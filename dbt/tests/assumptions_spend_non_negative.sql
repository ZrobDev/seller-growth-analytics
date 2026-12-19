-- Returns offending rows: cost_per_lead_brl must be >= 0.
select * from {{ ref('stg_assumptions__channel_spend') }} where cost_per_lead_brl < 0
