"""sga command line: download and load."""

import argparse
import sys

from sga.download import SgaError, download_all
from sga.load import load_all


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
    a = p.parse_args(argv)
    try:
        if a.cmd == "download":
            download_all(a.lock, a.data_dir, a.dataset, a.write_lock)
        else:
            load_all(a.lock, a.data_dir, a.assumptions_dir)
    except SgaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
