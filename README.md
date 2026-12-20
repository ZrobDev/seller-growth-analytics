# seller-growth-analytics

Growth analytics for a marketplace's small-business sellers: funnel, cohort retention, MRR movements
and CAC / LTV / payback by acquisition channel. It is built on Olist's two public Kaggle datasets
(Brazil, 2016-2018) with DuckDB and dbt.

Not affiliated with Olist. Data © Olist, published on Kaggle under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The raw files are
downloaded at run time and never committed. The aggregates below carry the same licence and are
non-commercial. The code is MIT ([LICENSE](LICENSE)); security reports go through
[SECURITY.md](SECURITY.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/stack-dark.png">
  <img alt="Pipeline: Kaggle CSVs go through the sga CLI (pinned, sha256-checked) into DuckDB; dbt builds staging, the int_seller_months spine and the marts. Modeled assumptions feed the load, and GitHub Actions runs dbt build on every PR." src="docs/stack.png">
</picture>

Diagram made with [stack-diagram](https://github.com/caru-ini/stack-diagram) (MIT); its source is
[`docs/diagram/`](docs/diagram/). Logos are trademarks of their owners.

## Real and modeled

| Source | Real or modeled |
|---|---|
| Marketing funnel: MQLs, origin channel, closed deals | Real (Olist marketing funnel dataset) |
| Seller activity: delivered orders, GMV | Real (Olist e-commerce dataset), joined on `seller_id` |
| Marketing spend: cost per MQL by channel | **Modeled**: [`assumptions/spend.yml`](assumptions/spend.yml) |
| Billing: monthly plan fee plus commission on GMV, and the subscription, MRR, churn, CAC and LTV built on it | **Modeled**: [`assumptions/billing.yml`](assumptions/billing.yml) |

Modeled values are illustrative, not Olist prices. Every metric states which kind it is in
[`metrics.yml`](metrics.yml). The decisions are in [`docs/adr/`](docs/adr/).

## Run it

Requires [uv](https://docs.astral.sh/uv/). The Kaggle token is optional: both datasets download
anonymously.

```bash
uv sync
uv run sga download    # pinned versions, sha256-checked against SOURCES.lock
uv run sga load        # CSVs and assumptions -> DuckDB schema raw
uv run dbt build --project-dir dbt --profiles-dir dbt
uv run pytest -q
```

The warehouse is `data/warehouse/sga.duckdb`; set `SGA_DUCKDB_PATH` to use another file. To check
a change, follow [`docs/verification.md`](docs/verification.md).

To publish the marts to a Google Sheet, share the sheet with a service account as Editor, put
`GOOGLE_SERVICE_ACCOUNT_JSON` (the account's JSON key) and `SGA_SHEET_ID` in the environment, and
run `uv run sga export-sheet`. Each mart gets a tab, plus an `About` tab with the commit and
licence; every run clears and rewrites them. The maintainer's run:
`doppler run -p data-projects -c prd -- uv run sga export-sheet --sha "$(git rev-parse --short HEAD)"`.

## Models

- `staging`: typed views over the raw Olist tables and the assumptions.
- `intermediate.int_seller_months`: one row per seller per month, from the seller's first
  delivered order to `observation_end`. It is the single source of truth for subscription, MRR and
  movements (new, expansion, contraction, churn, reactivation).
- `marts`: they only aggregate the spine and staging.
  - `fct_funnel`: MQL month × channel, from MQL to close to first sale to retained.
  - `fct_mrr_movements`: the monthly MRR bridge, ARR, NRR and GMV.
  - `fct_seller_cohorts`: retention by first-sale cohort, for funnel-linked sellers.
  - `fct_channel_unit_economics`: CAC, LTV and payback by channel.

Tests reconcile each mart against independent queries: the MRR bridge against the spine, GMV
against delivered items, funnel stages against staging, and churn across marts. The profiling
numbers are in [`docs/profiling.md`](docs/profiling.md).

## Limits

- Delivered orders end in 2018-08, the last complete month, so churn is only counted up to
  `observation_end` = 2018-05. That way every churn has its whole 3-month gap observed.
- Only 380 of the 842 closed-deal sellers ever appear in orders. Only 197 of them make a first sale
  by 2018-05. Across those sellers there are 18 churn events over 388 seller-months, so **every
  channel uses the pooled churn rate** (4.6% a month), and channel LTVs differ only through
  revenue per seller.
- CAC divides modeled spend by every activated seller, with no time cutoff. LTV uses only the
  sellers who first sold by 2018-05.
