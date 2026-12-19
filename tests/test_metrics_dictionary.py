"""Guard: metrics.yml documents every column of every table in schema `marts`, and nothing else."""

import os
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("name", "model", "column", "kind", "grain", "definition")


def load_dictionary() -> dict:
    return yaml.safe_load((ROOT / "metrics.yml").read_text())


def documented_columns(doc: dict) -> set[tuple[str, str]]:
    return {(e["model"], e["column"]) for e in doc["metrics"] + doc["dimensions"]}


def warehouse_path() -> Path:
    return ROOT / os.environ.get("SGA_DUCKDB_PATH", "data/warehouse/sga.duckdb")


def mart_columns(path: Path) -> set[tuple[str, str]]:
    con = duckdb.connect(str(path), read_only=True)
    try:
        rows = con.execute(
            "select table_schema || '.' || table_name, column_name "
            "from information_schema.columns where table_schema = 'marts'"
        ).fetchall()
    finally:
        con.close()
    return set(rows)


def test_structure() -> None:
    doc = load_dictionary()
    assert doc["source"]
    metrics = doc["metrics"]
    for m in metrics:
        missing = [k for k in REQUIRED if not m.get(k)]
        assert not missing, f"{m.get('name')}: missing {missing}"
        assert m["kind"] in {"real", "modeled"}, f"{m['name']}: kind {m['kind']}"
    for d in doc["dimensions"]:
        assert all(d.get(k) for k in ("model", "column", "description")), d
    names = [m["name"] for m in metrics]
    assert len(names) == len(set(names)), "duplicate metric names"
    pairs = [(e["model"], e["column"]) for e in metrics + doc["dimensions"]]
    assert len(pairs) == len(set(pairs)), "duplicate (model, column) pairs"


def test_matches_warehouse() -> None:
    path = warehouse_path()
    if not path.exists():
        pytest.skip(f"warehouse not built at {path}; run sga load and dbt build")
    documented = documented_columns(load_dictionary())
    actual = mart_columns(path)
    missing, extra = sorted(actual - documented), sorted(documented - actual)
    assert not missing and not extra, f"undocumented: {missing}; not in warehouse: {extra}"
