# Retro: week2-public-ci

- Date: 2026-12-19
- Repo: ZrobDev/seller-growth-analytics (public) · Branch: main · Range: 9cbd25c..406657c (16 commits since 2026-12-18)
- Previous: [2026-12-18-week1-mvp.md](2026-12-18-week1-mvp.md)
- Backlog: yes

## State
- `/retro apply` for week 1: the audit was all green, and two Failure-mode commands were corrected — #1 merged (a3761ab)
- The repo went public; `main` starts at 9da5cd5 (week 1 landed without a PR, owner's choice) — live on GitHub
- #2 MIT licence, SECURITY.md, AGENTS.md "public" — merged (38131a9)
- #3 ci.yml (python-ci@v1 plus a warehouse job: download, load, dbt build, pytest), security.yml (security.yml@v1), dependabot, `.github/rulesets/main-protection.json` — merged (cd952b2); ruleset applied by the owner, `active`
- #4 README pipeline diagram (stack-diagram v0.8.0, light/dark PNGs, source in `docs/diagram/`) — merged (406657c)
- #5 `sga report` plus the `artifact` job that publishes a `warehouse-report` to the PR Artifacts tab — merged (a17417f). It published on #5 for 2493a2c (`github-actions[bot]`, type `generic`)
- Security on `main` at 406657c: success. Remote has only `main` (merged branches deleted)

## Deviations
Plan: the week-2 plan given in chat on 2026-12-19, steps 0–3 ("stop at each gate"); week-2 line in the week-1 plan's Follow-ups

| Plan said | What was done | Why | Asked |
|---|---|---|---|
| CI runs its own gitleaks and zizmor jobs (private reusable unusable) | Calls `ZrobDev/devops-pipeline` security.yml@v1 and python-ci.yml@v1 | devops-pipeline is public now (premise false) | yes |
| Turn on `main-protection` after the checks pass | Wrote `.github/rulesets/main-protection.json`; the owner applied it | Owner's pattern in other repos: the agent prepares, the operator applies | no |
| PR artifacts might need the `gh pr-artifact` extension | `gh api --method PUT …/artifacts/{name}` in a job with `pull-requests: write` only | REST call taken from github/pr-artifacts-getting-started; no new tool | no |
| stack-diagram fetches logos in the sandbox | `fetch_icons.py` ran outside the sandbox after the script was read | svgl.app and cdn.jsdelivr.net are not on the sandbox allowlist | no |
| stack-diagram "pinned release" | v0.8.0, not the latest v0.11.0 | Repo rule: versions at least two weeks old | no |

## Owed
- [x] owner: `/cost` read; row added to `BUILD_LOG.md` ($14.08 at API rates, flat plan, not billed)
- [ ] owner: commit this retro by PR (`docs/retro/2026-12-19-week2-public-ci.md`, `docs/retro/README.md`) — a direct push to `main` is refused by the ruleset
- [ ] owner: `git branch -d feat/week1-mvp docs/retro-apply-2026-12-19 docs/public-basics ci/week2-ci docs/stack-diagram feat/pr-artifact-report` — local branches, all merged
- [ ] owner: optional `rm -rf "$HOME/.cache/ms-playwright"` — Chromium fetched for the diagram render only
- [ ] owner: decide on stray `data/warehouse/verify-6w4Vfw5U.duckdb` and `data/warehouse/verify.9ZoaGk9k` — carried from week 1
- [ ] owner: verify the Kaggle token path once (`KAGGLE_API_TOKEN=… uv run sga download --data-dir <scratch>`) — carried from week 1
- [ ] owner: approve the exporter's dependencies (httpx, google-auth) and a Google service account in Doppler — unblocks the Sheet exporter

## Verification loop
```bash
git log --oneline -1                                              # 406657c (or a later retro commit)
uv run --offline --no-sync pytest -q                              # 73 passed (warehouse present)
uv run --offline --no-sync ruff check . && uv run --offline --no-sync ruff format --check .   # All checks passed! / already formatted
uv run --offline --no-sync dbt build --project-dir dbt --profiles-dir dbt | grep 'Done\.'    # PASS=88 ERROR=0 SKIP=0
uv run --offline --no-sync sga report --out "$TMPDIR/r.md" && grep -c 'CC BY-NC-SA' "$TMPDIR/r.md"   # 1
git ls-files | grep -E '\.(csv|zip|duckdb)$'                      # nothing
gh api repos/ZrobDev/seller-growth-analytics/rulesets --jq '.[]|.name+" "+.enforcement'       # main-protection active
gh run list --branch main --workflow Security --limit 1 --json conclusion --jq '.[].conclusion'   # success
```

## Failure modes
| What broke | Where it hid | Root cause | Check that now forces it |
|---|---|---|---|
| Two week-1 mutation checks did not test the guard they named | docs/retro/2026-12-18-week1-mvp.md rows 2 and 4 | One named test was SKIPped behind a failing unit test; the other mutation removed a redundant clause | `review: does the mutation run show the named test as FAIL (not SKIP), with the whole guard removed?` |
| `gh pr create --body-file` could not find the body | `$TMPDIR/body.md` written in the sandbox, read by an unsandboxed `gh` | `$TMPDIR` differs (or is unset) outside the sandbox | `review: does any unsandboxed command reference $TMPDIR? Use the absolute scratchpad path` |
| zizmor flagged `ZrobDev/...@v1` as unpinned locally | local lint of `.github/` | CI runs zizmor with the `ZrobDev/*: ref-pin` policy; a bare local run does not | `zizmor --offline --config <policy file with "ZrobDev/*": ref-pin> --min-severity medium .github` exits 0 |
| Large scrape and docs results came back as search pointers, costing about 6 calls | firecrawl JSON printed via python and Bash | context-mode cuts outputs over a few KB (graduated lesson, 2026-12-02) | `review: is a large result read with Read offset/limit (≤45 lines), or a scraped page through its Markdown URL with grep?` |

## Process lessons
- Evidence: Failure-mode row 1, a5eef08. Rule: a mutation check names the test that must fail and asserts that test reads FAIL in the output, not that the run exited non-zero. Scope: project.
- Evidence: Failure-mode row 2; linux-vps-hardening retro 2026-11-20 (`2>$TMPDIR/e` resolved to `/e`). Rule: before any command run outside the sandbox, `grep -c '\$TMPDIR'` on it prints 0; shared files use the absolute scratchpad path. Scope: global-candidate.
- Evidence: #5 (`artifact` job). Rule: a job that writes to the PR runs no PR code; it gets only the report through upload/download-artifact. Scope: project.

## Decisions
- Kept: repo public since 2026-12-19; code MIT, Olist data and aggregates CC BY-NC-SA 4.0 (owner, #2)
- Kept: CI on `pull_request` only, reusing public devops-pipeline@v1; the warehouse job builds the real data on every PR (owner, #3)
- Kept: PR artifacts publish only aggregates, from a separate least-privilege job, via REST; fork PRs skipped (owner, #5)
- Kept: third-party tools pinned at the newest release at least two weeks old (stack-diagram v0.8.0, Playwright 1.65.3 run-only, actions by SHA) (AGENTS.md rule)
- Dropped: CI's own gitleaks and zizmor jobs — devops-pipeline is public (#3)

## Memory proposals
| Action | Note | Reason |
|---|---|---|
| update | owner-approval-style.md | Add: approving a plan with "stop at each gate" still means stopping again before committing each `gate.yaml`-listed file (workflows, pyproject, uv.lock); the owner approved each one separately on 2026-12-19 |

Status: applied 2026-12-19

## Skill feedback
none

Status: none

## Graduation candidates
- Before any command run outside the sandbox, `grep -c '\$TMPDIR'` on it prints 0; files shared with sandboxed steps use the absolute scratchpad path — test: 2 projects: linux-vps-hardening (2026-11-20 `2>$TMPDIR/e`), seller-growth-analytics (2026-12-19 `gh pr create --body-file`) → pass, graduated 2026-12-19 (omarchy-workstation-setup 956802c, fedora-workstation-setup #129)
- A mutation check asserts the named test reads FAIL, not SKIP — test: one project only → fails test

## Next session
1. `/retro apply` (memory proposal and one graduation candidate pending)
2. Run the verification loop above
3. Week 2 remainder, each with its own plan: Sheet exporter (needs the dependency approval in Owed), then agents and evals

Suggested skills: retro, data-engineering:etl-pipelines, devops:gha-author
