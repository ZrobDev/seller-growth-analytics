# 0002. Modeled assumptions

## Status

Accepted (values pending owner review).

## Context

Olist's public data holds real orders, sellers and a marketing funnel. It publishes no marketing
spend and no seller billing, yet CAC, LTV, MRR and payback need both.

## Decision

Two inputs are modeled; everything else is real Olist behaviour.

- Marketing spend: a cost per MQL for each of the 10 MQL origins (`assumptions/spend.yml`).
- Billing: a monthly plan fee, a commission on the seller's monthly GMV and a gross margin
  (`assumptions/billing.yml`).

The same billing file holds metric definitions and thresholds (churn gap, observation end,
minimum sample sizes, funnel windows). These are not prices, but they live with the other tunables.
The thresholds were set after profiling counts over the full load, not a sample.

`sga load` lands each file as an all-VARCHAR `raw.assumption_<stem>` table. dbt stages them in
`stg_assumptions__billing` and `stg_assumptions__channel_spend`, which cast the types and test them.
Each file carries `source: modeled`.

## Consequences

- Values are illustrative and tunable: change a YAML file, reload, rebuild. They are never Olist's
  real prices and must not be presented as such.
- Any metric using them is modeled in part. `metrics.yml` (written later) states real or modeled for
  every metric.
- Absolute CAC, LTV, MRR and payback depend on these inputs. Relative comparisons across channels
  and cohorts are the safer reading.
