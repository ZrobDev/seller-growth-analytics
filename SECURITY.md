# Security policy

## Reporting

Report suspected vulnerabilities **privately** through GitHub's "Report a vulnerability" button on
the Security tab. Do not open a public issue for these. Expect an acknowledgement within 7 days.

In scope:
- A secret, credential or personal detail committed to the repo or its history.
- An Olist row (ids, reviews, values) committed anywhere: only counts and aggregates may be.
- A way for `sga download` to write outside `data/` or to accept an unpinned file.

## What this repo guarantees

- **No secrets in the repo.** Secrets come from the environment at run time. The Kaggle token is
  optional, because the datasets download without it.
- **No raw data in the repo.** Raw files and the DuckDB warehouse live under `data/`, which
  `.gitignore` excludes; `tests/test_repo_hygiene.py` fails if any excluded file is tracked.
- **Pinned downloads.** `SOURCES.lock` pins each Kaggle dataset version and every file's sha256;
  a mismatch stops the download before anything is replaced.
- **Pinned dependencies.** Every Python dependency is pinned in `uv.lock`, resolved no newer than
  the `exclude-newer` date in `pyproject.toml`.

## What it does not guarantee

The datasets come from a third party. A pinned checksum proves the files did not change since they
were pinned, not that they are correct.
