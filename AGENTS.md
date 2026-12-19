# seller-growth-analytics: agent instructions

## Project overview

Growth analytics (funnel, cohorts, MRR movements, CAC/LTV/payback) for a marketplace's
small-business sellers, built on Olist's public Kaggle datasets: Kaggle -> DuckDB -> dbt. The repo
is public (since 2026-12-19): everything committed, including history, PR bodies and PR artifacts,
is published.

`AGENTS.md` is the canonical instruction file; `CLAUDE.md` is a relative symlink to it. Edit `AGENTS.md` only.

## Rules specific to this repo

- No employer, client or job-application name, data or document enters this repo, in code,
  fixtures, comments, commit messages, BUILD_LOG or retros.
- The Olist data is CC BY-NC-SA 4.0. Raw files are downloaded at run time into `data/` and never
  committed. No Olist row (ids, reviews, values) is copied into fixtures, docs, logs or retros:
  only counts and aggregates. Fixtures are synthetic, with prefixed ids (`seller_0001`).
- Published aggregates credit Olist, carry the same licence and stay non-commercial.
- Pin every dependency version, at least two weeks old (`exclude-newer`). Adding one is the
  owner's decision.
- Secrets come from Doppler (`data-projects` / `prd`) at run time, read from the environment.
  The Kaggle token is optional: public downloads work without it.
- Spend and billing are modeled (`assumptions/*.yml`); everything else is real Olist behaviour.
  Every metric says which in `metrics.yml`.
- A data-quality number written into docs, a test comment or a commit comes from a query over
  the full load, never a sample.
- `.gitignore` is the one list of what must never be committed; `tests/test_repo_hygiene.py`
  fails if any file it excludes is tracked. Stage files by name, never `git add -A`.

## Verify

Before claiming completion, state the task in one sentence. Choose checks from the
[verification runbook](docs/verification.md) and announce the exact commands and passing
criteria before running them. Run the checks and show actual output excerpts, excluding
secrets and individual Olist records.

Assess each requirement separately. Where relevant, check correctness, regressions, edge
cases, unnecessary complexity, conventions, security, performance and maintainability.
Never claim a skipped, interrupted, timed-out, failed or unexecuted check passed.
For delegated work, stop and report after three attempts on the same failing item
([loop constraints](loop-constraints.md)).

Use this report format. Write “None” for empty sections.

```markdown
## Verification

**Task:** [One sentence]

### Verified
| Requirement | Evidence | Result |
|---|---|---|

### Issues found
| Severity | Finding | Recommended fix |
|---|---|---|

### Unverified
- [What remains unchecked and why]
```

## Memory

- `docs/retro/`: one retro per session, newest first.
- `BUILD_LOG.md`: one row per agent run, with model, tokens and cost.
