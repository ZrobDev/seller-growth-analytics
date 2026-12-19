"""sga command line: download, load and report."""

import argparse
import sys
from pathlib import Path

from sga.download import SgaError, download_all
from sga.load import load_all
from sga.report import write_report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="sga")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="fetch pinned Kaggle datasets and verify them")
    d.add_argument("--dataset", help="only this owner/dataset slug")
    d.add_argument(
        "--write-lock", action="store_true", help="maintainer: record hashes in the lock"
    )
    d.add_argument("--data-dir", default="data")
    d.add_argument("--lock", default="SOURCES.lock")
    ld = sub.add_parser("load", help="load CSVs and assumptions into DuckDB schema raw")
    ld.add_argument("--data-dir", default="data")
    ld.add_argument("--lock", default="SOURCES.lock")
    ld.add_argument("--assumptions-dir", default="assumptions")
    r = sub.add_parser("report", help="Markdown summary of the built marts (aggregates only)")
    r.add_argument("--out", default="report.md")
    r.add_argument("--run-results", default="dbt/target/run_results.json")
    r.add_argument("--sha", default="local", help="commit the report describes")
    a = p.parse_args(argv)
    try:
        if a.cmd == "download":
            download_all(a.lock, a.data_dir, a.dataset, a.write_lock)
        elif a.cmd == "load":
            load_all(a.lock, a.data_dir, a.assumptions_dir)
        else:
            write_report(Path(a.out), Path(a.run_results), a.sha)
    except SgaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
