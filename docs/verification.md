# Verification runbook

Run from the repository root. Combine applicable rows, then report the evidence using
[Verify](../AGENTS.md#verify). These are agent instructions. Git does not enforce them.

| Change | Required checks |
|---|---|
| Documentation without data claims | Diff and scope, links, instructions and examples |
| Python utilities or tests | Fast checks |
| Download or loading logic | Fast checks and full pipeline |
| dbt models, macros or tests | Full pipeline and relevant SQL assertions |
| Billing or spending assumptions | Full pipeline and assumption validation |
| Metrics, profiling or published figures | Full pipeline and independent aggregate reconciliation |
| Repository safeguards | Fast checks including hygiene and gate tests, gate review and applicable negative tests |

## Fast checks

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
git diff --check HEAD
git status --porcelain -uall
```

- Pytest runs on synthetic fixtures offline. All collected tests must pass with no unexplained skips.
- Ruff reports `All checks passed!`.
- The formatter reports all files already formatted.
- The diff check exits zero without whitespace errors.
- Account for every modified and untracked path against the starting status and task scope.

With a provisioned environment matching the lockfile, these replace the first three commands.

```bash
uv run --offline --no-sync pytest -q
uv run --offline --no-sync ruff check .
uv run --offline --no-sync ruff format --check .
```

Review `git diff HEAD` for staged and unstaged changes. Read new files separately.
Follow relative links and check commands against their prerequisites. For agent instructions,
`test CLAUDE.md -ef AGENTS.md` must exit zero.

For safeguards, check all paths against [gate.yaml](../gate.yaml), including the file limit.
Escalate hits to the owner. Confirm the hygiene and gate tests ran. In a disposable copy,
exercise each changed guard with a matching synthetic violation. Confirm the mutation took
effect and the expected check failed, restore the copy, clear its Python bytecode caches and
rerun cleanly. Follow the [loop constraints](../loop-constraints.md).

## Full pipeline

Use a dedicated shell. The default warehouse is `data/warehouse/sga.duckdb`. For concurrent
work or a clean verification run, choose a fresh unit name and set the path **before loading**.

```bash
mkdir -p data/warehouse && workdir=$(mktemp -d data/warehouse/verify.XXXXXXXX) || exit 1
unit=${workdir##*/}
export SGA_DUCKDB_PATH="$workdir/sga.duckdb"
```

Run in order. Stop on failure. For isolation append `--target-path "target/$unit"` to the
dbt command below. Keep the same shell for profiling. The raw download cache is shared.

```bash
uv run sga download
uv run sga load
uv run dbt build --project-dir dbt --profiles-dir dbt
```

1. Each pinned dataset must match [SOURCES.lock](../SOURCES.lock). A cached
   `verified, skipped` means the file hashes matched.
2. Expect one row count per source table and assumption file. Compare the full load with
   [profiling results](profiling.md#load) and the row lists in [assumptions](../assumptions/).
3. Check the intended models and tests actually ran. Require zero errors and explain every
   warning and skip, including configuration warnings above the summary. Confirm the relevant
   business-rule and metric tests passed. SQL assertions that return violations must return zero rows.
4. For changed assumptions compare loaded and staged values, units, channel coverage and
   effective thresholds with the YAML. Recalculate affected totals independently using the
   modeled inputs. Keep modeled spend and billing distinct from observed behavior.
5. For a change to `sga export-sheet`, run it once against the maintainer's sheet (Doppler
   `data-projects/prd`), then read the tabs back: each mart tab has the mart's row count plus two
   (licence line and header), row 1 carries the CC BY-NC-SA credit, and a second run leaves the
   counts unchanged.

## Independent reconciliation

After loading, run [profiling.sql](profiling.sql) read-only on the same warehouse.
With the standalone DuckDB CLI, use the default command or the isolated equivalent.

```bash
duckdb -readonly data/warehouse/sga.duckdb < docs/profiling.sql
# Isolated warehouse
duckdb -readonly "$SGA_DUCKDB_PATH" < docs/profiling.sql
```

Without the CLI, use the provisioned Python environment. This prints every result set.

```bash
uv run --offline --no-sync python - <<'PY'
import os
from pathlib import Path

import duckdb

path = os.environ.get("SGA_DUCKDB_PATH") or "data/warehouse/sga.duckdb"
with duckdb.connect(path, read_only=True) as db:
    for statement in db.extract_statements(Path("docs/profiling.sql").read_text()):
        db.execute(statement)
        print([column[0] for column in db.description])
        for row in db.fetchall():
            print(row)
PY
```

Compare full-load counts, rates and windows with [profiling.md](profiling.md). For example,
Q7 uses first delivery as the anchor. Q4 uses close month. Compare Q7 seller and churn
counts for **each** origin with this query after building the intermediate model.

```sql
select coalesce(origin, '(not linked)') as channel, count(distinct seller_id) as sellers,
       count(*) filter (where movement_type = 'churn') as churn_events
from intermediate.int_seller_months
group by 1 order by 2 desc;
```

For new logic, derive expected aggregates directly from raw inputs independently of the
model. Match grain, filters and dates. Count duplicate keys and missing relationships.
Check gaps just below and at the churn threshold, the observation cutoff and reactivation.
Reconcile opening MRR plus signed movements to closing MRR and verify modeled fees and
spend against the assumptions. Investigate discrepancies before publishing.

Record only aggregates, never individual Olist records or secrets. Credit Olist and publish
derived aggregates non-commercially under CC BY-NC-SA 4.0.

## Troubleshooting

| Symptom | Action |
|---|---|
| Missing executable or import | Use the normal uv commands to provision the locked environment before using offline mode. |
| Read-only uv cache or lock error | Use an authorized writable cache via `UV_CACHE_DIR` or request access to the existing cache. A fresh cache may need network access for provisioning. |
| Missing raw files or hash mismatch | Rerun the pinned download and load. If mismatches persist, report them and preserve the lockfile. |
| DuckDB lock conflict | Wait for the writer to close or start with a fresh isolated path and load it before building. |
| Old assumption values | Reload YAML with the load step, then rebuild and profile the same warehouse. |
| dbt failure, skips or partial results | Inspect the first failure and the current target’s `run_results.json`. Fix the cause and rerun the full build without selectors. Check downstream tests ran. |
| New file missing from diff | Check porcelain status with all untracked files and inspect each new file directly. Stage only named files when authorized. |
