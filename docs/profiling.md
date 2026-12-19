# Profiling results (full load, aggregates only)

Queries: `docs/profiling.sql`, run 2026-12-18 over the full `raw.*` load of the pinned Kaggle
versions (`SOURCES.lock`, both v2). Olist data, CC BY-NC-SA 4.0. Counts and rates only.

## Load

| table | rows |
|---|---|
| raw.orders | 99,441 |
| raw.order_items | 112,650 |
| raw.sellers | 3,095 |
| raw.closed_deals | 842 |
| raw.marketing_qualified_leads | 8,000 |

## Q1. Order months

Orders run 2016-09 to 2018-10. 2018-08 is the last complete month: 6,512 orders, 6,351
delivered. 2018-09 has 16 orders and 2018-10 has 4, none delivered. Before 2017-01 the data is
sparse: 2016-11 is missing, and 2016-12 has 1 order.
So `observation_end` = 2018-08 − 3 = **2018-05**.

## Q2. Match rate

| closed-deal sellers | order sellers | linked | share of deals linked | share of order sellers linked |
|---|---|---|---|---|
| 842 | 3,095 | 380 | 45.1% | 12.3% |

## Q3. Deal closes

Closes run 2017-12 to 2018-11 and peak in 2018-04 (207). 665 of 842 close by 2018-05.
By MQL origin, closed deals: organic_search 271, paid_search 195, unknown 193 (the
`unknown` bucket is 1,099 MQLs with a literal `'unknown'` origin plus 60 NULLs: Q6; U2 staging
maps NULL to `unknown`), social 75, direct_traffic 56, referral 24, email 15, display 6, other 4,
other_publicities 3.

## Q4. Churn exposure per channel (linked sellers, anchor = close month)

| origin | linked sellers | in window | seller-months at risk | churn events |
|---|---|---|---|---|
| organic_search | 113 | 104 | 224 | 37 |
| paid_search | 101 | 88 | 205 | 23 |
| unknown | 85 | 80 | 175 | 28 |
| direct_traffic | 31 | 28 | 64 | 11 |
| social | 31 | 26 | 57 | 6 |
| referral | 9 | 9 | 19 | 1 |
| email | 6 | 6 | 14 | 3 |
| other | 2 | 2 | 3 | 1 |
| display | 2 | 2 | 5 | 1 |

Against the proposed thresholds (`min_n` 30, `min_churn_events` 10), the split depends on
which count `min_n` tests (open, for the owner):
- **Linked sellers:** organic_search, paid_search, unknown and direct_traffic (31, 11 events)
  get their own rate. Social (31 sellers, 6 events) is pooled. Referral, email, other and
  display fold into `other` (19 sellers, under `min_n`, so pooled).
- **Sellers in the window:** direct_traffic (28) and social (26) also fold into `other`, which
  then holds 73 sellers and 23 events and gets its own rate. Three named channels keep theirs.

**Go/no-go:** go. Not every channel falls back to pooled churn.

**Finding for the owner:** 93 of the 111 churn events (84%) are dated to the close month (Q5
recounts the 93 independently of Q4). These
are sellers with no delivered order in the first 3 months after close. With the fee anchored at
close, most measured churn is sellers who never started selling, not active sellers who stopped.
Exposure is short: 766 seller-months at risk over 345 linked sellers in the window (about 2.2 each), because closes cluster in
2018-01 to 2018-05 and `observation_end` is 2018-05.

## Q7. Churn under the approved anchor (first delivered order, every seller)

The owner moved the billing anchor from the close month to the first delivered order (2026-12-18).
Q7 recounts churn from the raw tables. The count matches `int_seller_months` exactly per origin:
1,482 churn events dated up to 2018-05 over 2,445 sellers.

| population | sellers | seller-months at risk | churn events | monthly churn |
|---|---|---|---|---|
| funnel-linked | 197 | 388 | 18 | 4.6% |
| not linked | 2,248 | 15,391 | 1,464 | 9.5% |

Linked sellers per origin (sellers / churn events): organic_search 62 / 6, paid_search 50 / 4,
unknown 45 / 3, direct_traffic 16 / 2, social 12 / 1, referral 5 / 0, email 4 / 2, other 2 / 0,
display 1 / 0. At-risk months are subscribed months plus churn months, from the spine.

**Go/no-go trigger (plan):** under this anchor no channel reaches `min_churn_events` (10), so every
channel would fall back to the pooled linked rate. That rate rests on 18 events. This is
raised with the owner before Batch E.
