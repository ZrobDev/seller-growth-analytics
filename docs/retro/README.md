# Retros

One file per session, newest first, written by the `retro` skill and committed by the operator. Each retro carries its own verification loop and owed actions; read the newest one first.

## Index
- 2026-12-19 [week2-sheet-exporter](2026-12-19-week2-sheet-exporter.md) — docs/retro-apply-week2, 406657c..5812d13 — a transport adapter's test asserts the timeout it forwards
- 2026-12-19 [week2-public-ci](2026-12-19-week2-public-ci.md) — main, 9cbd25c..406657c — never pass $TMPDIR to an unsandboxed command
- 2026-12-18 [week1-mvp](2026-12-18-week1-mvp.md) — feat/week1-mvp, 9f12b7c..9cbd25c — copied DuckDB files break views; load fresh per unit

## Graduated
Rules from this repo that passed the two-project-or-one-hour test and now live in the maintainer's global lessons file.
- 2026-12-19 before any command run outside the sandbox, `grep -c '\$TMPDIR'` on it prints 0; shared files use the absolute scratchpad path — [week2-public-ci](2026-12-19-week2-public-ci.md)
