# 0003. Billing anchor and churn

## Status

Accepted. Owner decisions of 2026-12-18.

## Context

The first design anchored a seller's modeled subscription at the funnel close month for
funnel-linked sellers. Profiling over the full load found that 93 of 111 churn events (84%) were
sellers who never sold in their first 3 months. The funnel's first-sale stage already measures
that. Counting it again as churn double-counts it and depresses LTV.

## Decision

- Billing anchor: the first delivered order month, for every seller. This replaces the close month.
- Churn: 3 consecutive months with no delivered order. The churn is dated to the first of those
  months. A later order is a reactivation.
- `observation_end` is the last complete month (2018-08) minus 3, so 2018-05. Activity is read
  through 2018-08, so every churn dated by 2018-05 has its whole gap observed.
- LTV churn rate: a channel uses its own rate only with at least `min_n` (30) spine sellers and at
  least `min_churn_events` (10) churn events. Otherwise it uses the pooled linked rate.
- `min_n` counts spine sellers: funnel-linked sellers who first sold by `observation_end`.
  Channels under `min_n` fold into `other`.

## Consequences

- Today every channel is pooled. The pooled rate rests on 18 churn events over 388 linked
  seller-months at risk, so channel LTVs differ only by ARPA. `metrics.yml` and the README say so.
- CAC counts all-time activated sellers, while LTV and ARPA use sellers who first sold by
  `observation_end`.
- Funnel first-sale and retention stages use fully observed windows only.
- Changing the thresholds or the churn gap is a change to `assumptions/billing.yml`, then a reload
  and rebuild.
