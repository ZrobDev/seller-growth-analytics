"""Land the downloaded CSVs and the assumptions YAML in DuckDB schema `raw`."""

import datetime
import os
import re
from pathlib import Path

import duckdb
import yaml

from sga.download import SgaError, dataset_dir, diff_files, hash_dir, read_lock

IDENT = re.compile(r"^[a-z][a-z0-9_]*$")


def table_name(filename: str) -> str:
    stem = Path(filename).stem.lower().removeprefix("olist_").removesuffix("_dataset")
    if not IDENT.match(stem):
        raise SgaError(f"cannot derive a table name from {filename}")
    return stem


def cell(v: object) -> str | None:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return None
    if isinstance(v, datetime.date):  # datetime is a date subclass
        return v.isoformat()
    if isinstance(v, (str, int, float)):
        return str(v)
    raise TypeError


def read_assumptions(path: Path) -> tuple[str, list[str], list[list[str | None]]]:
    """Return (table, columns, rows) for one assumptions yml."""
    if not IDENT.match(path.stem):
        raise SgaError(f"{path.name}: file stem must match {IDENT.pattern}")
    try:
        doc = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as e:
        raise SgaError(f"{path.name}: cannot parse: {e}") from None
    rows = doc.get("rows") if isinstance(doc, dict) else None
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise SgaError(f"{path.name}: needs a top-level `rows` list of mappings, non-empty")
    cols = list(rows[0])
    for c in cols:
        if not isinstance(c, str) or not IDENT.match(c):
            raise SgaError(f"{path.name}: key {c!r} must match {IDENT.pattern}")
    out = []
    for r in rows:
        if list(r) != cols and set(r) != set(cols):
            raise SgaError(f"{path.name}: every row must have the same keys")
        try:
            out.append([cell(r[c]) for c in cols])
        except TypeError:
            raise SgaError(f"{path.name}: values must be scalars") from None
    return f"assumption_{path.stem}", cols, out


def load_all(
    lock_path: str | Path = "SOURCES.lock",
    data_dir: str | Path = "data",
    assumptions_dir: str | Path = "assumptions",
) -> None:
    lock = read_lock(lock_path)
    csvs = {}  # table -> csv path
    for slug, entry in lock.items():
        if not entry["files"]:
            raise SgaError(f"{slug}: nothing pinned or downloaded; run `sga download`")
        ddir = dataset_dir(data_dir, slug)
        if bad := diff_files(entry["files"], hash_dir(ddir) or {}):
            raise SgaError(
                f"{slug}: raw files do not match lock ({', '.join(bad)}); run `sga download`"
            )
        for f in entry["files"]:
            path = ddir / f
            t = table_name(f)
            if t in csvs:
                raise SgaError(f"table name collision on raw.{t}")
            csvs[t] = path
    adir = Path(assumptions_dir)
    ymls = sorted(adir.glob("*.yml")) if adir.is_dir() else []
    assumptions = [read_assumptions(p) for p in ymls]
    for t, _, _ in assumptions:
        if t in csvs:
            raise SgaError(f"table name collision on raw.{t}")

    db = Path(os.environ.get("SGA_DUCKDB_PATH") or "data/warehouse/sga.duckdb")
    db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db))
    counts = {}
    try:
        con.begin()
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for t, path in csvs.items():
            con.execute(
                f'CREATE OR REPLACE TABLE raw."{t}" AS '
                "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
                [str(path)],
            )
            counts[t] = con.execute(f'SELECT count(*) FROM raw."{t}"').fetchone()[0]
        for t, cols, rows in assumptions:
            ddl = ", ".join(f'"{c}" VARCHAR' for c in cols)
            con.execute(f'CREATE OR REPLACE TABLE raw."{t}" ({ddl})')
            con.executemany(f'INSERT INTO raw."{t}" VALUES ({", ".join("?" * len(cols))})', rows)
            counts[t] = len(rows)
        keep = {t for t, _, _ in assumptions}
        existing = con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
        ).fetchall()
        for (t,) in existing:
            if t.startswith("assumption_") and t not in keep:
                con.execute(f'DROP TABLE raw."{t}"')
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()
    for t, n in counts.items():
        print(f"raw.{t}: {n} rows")
