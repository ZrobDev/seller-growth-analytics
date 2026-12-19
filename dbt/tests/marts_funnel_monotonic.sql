-- Fails (returns rows) when a funnel stage exceeds the stage before it.
select funnel_key
from {{ ref('fct_funnel') }}
where mqls < closed_deals
    or closed_deals < first_sale_eligible_deals
    or first_sale_eligible_deals < first_sale_deals
    or first_sale_eligible_deals < retained_eligible_deals
    or first_sale_deals < retained_deals
    or retained_eligible_deals < retained_deals
