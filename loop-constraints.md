# Loop constraints

Binding rules for delegated work in this repo. The path denylist is in `gate.yaml`.

- Never commit or print a secret. Secrets come from Doppler (`data-projects` / `prd`) through the
  environment, never from `/run/secrets` (nothing here runs in a container).
- Never commit anything under `data/`: it holds raw Olist files (CC BY-NC-SA), which are
  row-level records. Fixtures are synthetic, with prefixed ids.
- Builders add no dependencies and touch only the files in their unit spec. `pyproject.toml`,
  `uv.lock`, `dbt/dbt_project.yml` and shared sources YAML belong to the main session.
- Parallel builders each use their own warehouse (`SGA_DUCKDB_PATH=data/warehouse/<unit>.duckdb`)
  and dbt target path (`--target-path target/<unit>`). One YAML file per model.
- Never weaken, skip or delete a test to make a gate pass. A test replaced by a stronger one is
  named as such in the commit.
- Every guard gets broken once, with the mutation confirmed to have matched, before it is
  trusted; then restore it and clear `__pycache__`.
- Week 1 works on a local branch; the owner approves every commit. Never push, merge or
  force-push.
- Attempt caps: 3 tries on the same failing item, then stop and report.
