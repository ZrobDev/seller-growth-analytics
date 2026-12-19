-- Fails (returns rows) when the channel table does not add back to its sources.
with t as (
    select sum(mqls) as mqls, sum(closed_deals) as closed_deals, sum(spend_brl) as spend_brl, sum(churn_events) as churn_events
    from {{ ref('fct_channel_unit_economics') }}
),

src as (
    select
        (select count(*) from {{ ref('stg_funnel__mqls') }}) as mqls,
        (select count(*) from {{ ref('stg_funnel__closed_deals') }}) as closed_deals,
        (select sum(c.cost_per_lead_brl) from {{ ref('stg_funnel__mqls') }} as m
            inner join {{ ref('stg_assumptions__channel_spend') }} as c on m.origin = c.channel) as spend_brl,
        (select count(*) from {{ ref('int_seller_months') }} where is_funnel_linked and movement_type = 'churn') as churn_events
)

select t.*, src.mqls as src_mqls, src.closed_deals as src_closed_deals, src.spend_brl as src_spend_brl, src.churn_events as src_churn_events
from t cross join src
where t.mqls <> src.mqls or t.closed_deals <> src.closed_deals
   or t.spend_brl <> src.spend_brl or t.churn_events <> src.churn_events
