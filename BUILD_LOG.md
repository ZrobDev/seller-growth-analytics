# Build log

One row per agent run. `Tokens` is the total a subagent reports on completion. `Est. $` is
**indicative only**: tokens × the model's API *input* rate, which overstates cached input
(cache reads cost about 5% of that rate) and understates output. The build runs on a flat
Claude plan, so no dollar here is money actually billed.
Main-session rows record the session's own measured usage at batch end, where available.

Rates (USD per MTok, API list, cached 2026-11-03): haiku-5.5 $0.10 in / $0.50 out;
sonnet-5.5 $2 in / $10 out / $0.10 cache read; opus-5.5 $4 in / $20 out / $0.20 cache read.

| Date | Batch / unit | Agent | Model | Tokens | Duration | Outcome | Est. $ |
|---|---|---|---|---|---|---|---|
| 2026-12-18 | plan / reuse-pattern scan | Explore | sonnet | 71,912 | 41 s | report | 0.14 |
| 2026-12-18 | plan / agent-team scan | Explore | sonnet | 62,304 | 38 s | report | 0.12 |
| 2026-12-18 | plan / v1 critique | architect | opus | 86,127 | 323 s | 8 findings, 8 kept | 0.34 |
| 2026-12-18 | A / U1 download + load | de-builder | sonnet | 52,398 | 97 s | done, 61 tests | 0.10 |
| 2026-12-18 | A / U1 review | de-reviewer | sonnet | 53,269 | 46 s | 6 findings, 6 kept | 0.11 |
| 2026-12-18 | A / U1 review fixes | de-builder | sonnet | 64,587 | 84 s | done, 68 tests | 0.13 |
| 2026-12-18 | B / funnel scout | de-scout | haiku | 53,046 | 66 s | profile, nothing blocked | 0.01 |
| 2026-12-18 | B / e-commerce scout | de-scout | haiku | 68,265 | 113 s | profile, nothing blocked | 0.01 |
| 2026-12-18 | C / U2 funnel staging | de-builder | sonnet | 46,579 | 86 s | done, 12/12 dbt | 0.09 |
| 2026-12-18 | C / U3 e-commerce staging | de-builder | sonnet | 48,149 | 118 s | done, 16/16 dbt | 0.10 |
| 2026-12-18 | C / U4 assumptions + ADR 0002 | de-builder | sonnet | 49,354 | 110 s | done, 18/18 dbt | 0.10 |
| 2026-12-18 | C / staging review | de-reviewer | sonnet | 57,390 | 81 s | approve; 7 findings, 4 kept, 3 rejected | 0.11 |
| 2026-12-18 | D / U5 int_seller_months | de-builder | sonnet | 49,221 | 90 s | done, 52/52 dbt | 0.10 |
| 2026-12-18 | D / U5 review | de-reviewer | sonnet | 49,628 | 62 s | approve; 3 findings, 3 kept | 0.10 |
| 2026-12-18 | E / U6 funnel mart | de-builder | sonnet | 56,509 | 129 s | done, 7/7 dbt | 0.11 |
| 2026-12-18 | E / U7 MRR movements mart | de-builder | sonnet | 49,334 | 96 s | done, 6/6 dbt | 0.10 |
| 2026-12-18 | E / U8 cohort mart | de-builder | sonnet | 46,929 | 59 s | done, 6/6 dbt | 0.09 |
| 2026-12-18 | E / U9 unit economics mart | de-builder | sonnet | 64,238 | 151 s | done, 6/6 dbt | 0.13 |
| 2026-12-18 | E / funnel + cohorts review | de-reviewer | sonnet | 52,394 | 62 s | changes requested; 4 findings, 4 kept | 0.10 |
| 2026-12-18 | E / MRR + unit economics review | de-reviewer | sonnet | 59,083 | 78 s | approve; 5 findings, 3 kept, 2 rejected | 0.12 |
| 2026-12-18 | E / U6 review fixes | de-builder | sonnet | 66,338 | 100 s | done, 290 first sales | 0.13 |
| 2026-12-18 | E / U7 review fix | de-builder | sonnet | 56,437 | 89 s | done | 0.11 |
| 2026-12-18 | E / U8 review fixes | de-builder | sonnet | 53,000 | 78 s | done | 0.11 |
| 2026-12-18 | E / U9 review fixes | de-builder | sonnet | 77,914 | 103 s | done, unit test added | 0.16 |
| 2026-12-18 | F / U10 metrics.yml + ADR 0001/0003 | de-builder | sonnet | 60,518 | 91 s | done, 71 tests | 0.12 |
| 2026-12-18 | F / review | de-reviewer | sonnet | 72,558 | 97 s | changes requested; 3 findings, 3 kept | 0.15 |

## Week 1 totals (subagents)

26 subagent runs: 23 sonnet (1,320,043 tokens), 2 haiku (121,311), 1 opus (86,127); 1,527,481
tokens in all, **indicative** $2.99 at the input rates above (not money billed). The main session
(opus) is not in these rows. `/cost` below is measured for this session, and it already includes
the subagents' usage, so do not add it to the indicative total.

| Date | Scope | Main-session usage (`/cost`) |
|---|---|---|
| 2026-12-18 | batch A to close (step 0 and planning ran in an earlier session) | $23.98 estimated at API rates (flat plan, not billed): opus $16.43, sonnet $4.68, fable $2.82, haiku $0.05; API time 1h 2m 40s, wall 2h 9m 19s |
| 2026-12-19 | week-1 `/retro apply`, going public, week 2 steps 0-3 (#1-#5), retro | $14.08 estimated at API rates (flat plan, not billed): opus $12.73, fable $1.34, haiku $0.0002; mods' model calls $0.96 of the total; no subagents; API time 26m 43s, wall 3h 18m 35s |
| 2026-12-19 | week-2 `/retro apply`, Sheet exporter (#7), retro-apply record and retro (#8) | $10.24 estimated at API rates (flat plan, not billed): opus $7.46, fable $2.78, haiku $0.0003; mods' model calls $0.49 of the total; no subagents; API time 14m 56s, wall 7h 33m 36s |
