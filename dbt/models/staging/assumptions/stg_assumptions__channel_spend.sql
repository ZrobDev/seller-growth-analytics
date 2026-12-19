-- Modeled cost per MQL by channel (assumptions/spend.yml), typed. One row per channel.
select
    channel,
    cast(cost_per_lead_brl as decimal(18, 2)) as cost_per_lead_brl
from {{ source('assumptions', 'assumption_spend') }}
