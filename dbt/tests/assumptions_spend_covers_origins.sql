-- Every MQL origin has a modeled cost per lead, and every modeled channel is a real origin.
-- Returns the channels missing on either side.
with origins as (select distinct origin as channel from {{ ref('stg_funnel__mqls') }}),
spend as (select channel from {{ ref('stg_assumptions__channel_spend') }})
select channel, 'origin without spend' as problem from origins where channel not in (select channel from spend)
union all
select channel, 'spend without origin' from spend where channel not in (select channel from origins)
