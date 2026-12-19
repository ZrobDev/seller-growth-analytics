# 0001. Architecture

## Status

Accepted.

## Context

The project turns Olist's public Kaggle datasets (CC BY-NC-SA 4.0) into growth metrics for a
portfolio. It must run on a laptop, reproduce from a clean checkout, and never ship Olist rows.

## Decision

- Local DuckDB plus dbt. No orchestrator and no cloud in week 1.
- Source files are pinned Kaggle versions. `SOURCES.lock` records the version and a sha256 for every
  file. `sga download` fails closed: a missing lock entry or a hash mismatch stops the run.
- The downloader uses only the standard library, so it adds no dependency.
- `sga load` lands every source as an all-VARCHAR `raw.*` table. Staging models do the casts, so a
  bad value surfaces in one place with a test.
- Layers: staging, then intermediate, then marts. `int_seller_months` is the one spine that owns
  subscription, MRR and movements. Marts only aggregate it, so no metric re-derives them.
- Tests are reconciliations against independent queries over the raw tables, not restatements of the
  model SQL. A guard test keeps `metrics.yml` in step with the mart columns.
- `data/` is never committed, because the files are row-level Olist records under a
  non-commercial, share-alike licence. Fixtures are synthetic.

## Consequences

- A rebuild is `sga download`, `sga load`, `dbt build`, with the same result every time.
- A new Kaggle version needs a deliberate `SOURCES.lock` change.
- No scheduling, retries or alerts. That is acceptable for a static historical dataset.
- Published aggregates credit Olist and stay non-commercial.
