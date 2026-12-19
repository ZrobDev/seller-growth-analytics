import hashlib
import json

import duckdb
import pytest

from sga.cli import main
from sga.download import SgaError
from sga.load import load_all

SLUG = "owner/synthetic-set"
FILES = {
    "olist_order_items_dataset.csv": 'order_id,zip,note\no_1,01234,"a, b"\no_2,98765,"line1\nline2"\n',
    "product_category_name_translation.csv": "a,b\nx,y\n",
}


def sha(c: str | bytes) -> str:
    return hashlib.sha256(c.encode() if isinstance(c, str) else c).hexdigest()


def write_raw(env, files):
    """Write raw files and a lock whose hashes match them."""
    d = env / "data/raw/synthetic-set"
    d.mkdir(parents=True, exist_ok=True)
    for n, c in files.items():
        (d / n).write_bytes(c.encode() if isinstance(c, str) else c)
    lock = {SLUG: {"version": 2, "files": {n: sha(c) for n, c in files.items()}}}
    (env / "lock.json").write_text(json.dumps(lock))


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("SGA_DUCKDB_PATH", str(tmp_path / "wh" / "t.duckdb"))
    write_raw(tmp_path, FILES)
    (tmp_path / "assump").mkdir()
    return tmp_path


def load(env):
    load_all(env / "lock.json", env / "data", env / "assump")


def rows(env, sql):
    con = duckdb.connect(str(env / "wh" / "t.duckdb"), read_only=True)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_load_tables_and_values(env, capsys):
    load(env)
    names = {
        r[0]
        for r in rows(
            env, "SELECT table_name FROM information_schema.tables WHERE table_schema='raw'"
        )
    }
    assert names == {"order_items", "product_category_name_translation"}
    assert rows(
        env,
        "SELECT count(*) FROM information_schema.columns WHERE table_schema='raw' "
        "AND data_type <> 'VARCHAR'",
    ) == [(0,)]
    assert rows(env, "SELECT zip, note FROM raw.order_items ORDER BY order_id") == [
        ("01234", "a, b"),
        ("98765", "line1\nline2"),
    ]
    assert "raw.order_items: 2 rows" in capsys.readouterr().out


def test_idempotent_and_assumption_drop(env):
    y = env / "assump" / "spend.yml"
    y.write_text(
        "description: x\nrows:\n  - {k: a, n: 1, f: 1.5, b: true, d: 2024-01-02, z: null}\n"
    )
    load(env)
    sql = "SELECT table_name FROM information_schema.tables WHERE table_schema='raw' ORDER BY 1"
    first = rows(env, sql)
    load(env)
    assert rows(env, sql) == first and ("assumption_spend",) in first
    assert rows(env, "SELECT k, n, f, b, d, z FROM raw.assumption_spend") == [
        ("a", "1", "1.5", "true", "2024-01-02", None)
    ]
    y.unlink()
    load(env)
    assert ("assumption_spend",) not in rows(env, sql)


def test_missing_assumptions_dir_ok(env):
    load_all(env / "lock.json", env / "data", env / "nope")


@pytest.mark.parametrize(
    "name, body",
    [
        ("Bad-Stem.yml", "rows: [{a: 1}]"),
        ("ok.yml", "rows: [{Bad: 1}]"),
        ("ok.yml", "rows: [{a: [1, 2]}]"),
        ("ok.yml", "description: no rows"),
        ("ok.yml", "rows: []"),
        ("ok.yml", "rows: [{a: 1}, {b: 2}]"),
    ],
)
def test_assumption_contract_errors(env, name, body):
    (env / "assump" / name).write_text(body)
    with pytest.raises(SgaError):
        load(env)


def test_failure_keeps_previous_state(env):
    (env / "assump" / "spend.yml").write_text("rows: [{k: a}]")
    load(env)
    state = "SELECT table_name FROM information_schema.tables WHERE table_schema='raw' ORDER BY 1"
    before = rows(env, state)
    # first CSV changes (its CREATE OR REPLACE runs inside the transaction), second is
    # invalid UTF-8 with a matching lock hash, so read_csv itself fails after begin()
    write_raw(
        env,
        {
            "olist_order_items_dataset.csv": "order_id,zip,note\no_1,1,n\n",
            "product_category_name_translation.csv": b"a,b\n\xff\xfe,y\n",
        },
    )
    (env / "assump" / "spend.yml").write_text("rows: [{k: a}, {k: b}]")
    with pytest.raises(duckdb.Error):
        load(env)
    assert rows(env, state) == before
    assert rows(env, "SELECT count(*) FROM raw.order_items") == [(2,)]
    assert rows(env, "SELECT count(*) FROM raw.product_category_name_translation") == [(1,)]
    assert rows(env, "SELECT count(*) FROM raw.assumption_spend") == [(1,)]


def test_empty_or_malformed_lock(env):
    for body in (
        "{}",
        json.dumps({"o/..": {"version": 2, "files": {}}}),
        json.dumps({SLUG: {"files": {}}}),
        json.dumps({SLUG: {"version": 2}}),
    ):
        (env / "lock.json").write_text(body)
        with pytest.raises(SgaError):
            load(env)


def test_tampered_raw_file_rejected(env):
    (env / "data/raw/synthetic-set/product_category_name_translation.csv").write_text("a,b\nx,z\n")
    with pytest.raises(SgaError, match="sga download"):
        load(env)


def test_missing_raw_file_mentions_download(env, capsys):
    (env / "data/raw/synthetic-set/olist_order_items_dataset.csv").unlink()
    rc = main(
        [
            "load",
            "--lock",
            str(env / "lock.json"),
            "--data-dir",
            str(env / "data"),
            "--assumptions-dir",
            str(env / "assump"),
        ]
    )
    assert rc == 1 and "sga download" in capsys.readouterr().err
