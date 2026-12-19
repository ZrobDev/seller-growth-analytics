-- Unit-economics churn events equal the MRR mart's churn movements of funnel-linked sellers.
-- Both marts aggregate int_seller_months, so a mismatch means one of them filters differently.
with ue as (select sum(churn_events) as n from {{ ref('fct_channel_unit_economics') }}),
mrr as (select sum(churned_sellers_linked) as n from {{ ref('fct_mrr_movements') }})
select ue.n as unit_economics_churn, mrr.n as mrr_linked_churn
from ue, mrr
where ue.n is distinct from mrr.n
