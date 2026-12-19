"""Nothing that .gitignore excludes may be tracked, and fixtures hold no real Olist ids.

.gitignore stops a file from being added by accident, but not one added with `git add -f` or
before its ignore line existed. `git ls-files --cached --ignored --exclude-standard` lists exactly
those files, at any depth, with git's own matching rules, so .gitignore stays the one list of
what must never be committed.

Olist ids are 32 lowercase hex characters. Fixtures are synthetic with prefixed ids
(`seller_0001`), so a 32-hex token in a fixture means real rows were copied in (CC BY-NC-SA).
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
OLIST_ID = re.compile(r"\b[0-9a-f]{32}\b")


def tracked_but_ignored(repo: Path) -> list[str]:
    out = subprocess.run(
        # core.excludesFile off: only the repo's own .gitignore counts.
        ["git", "-C", str(repo), "-c", "core.excludesFile=/dev/null", "ls-files", "--cached"]
        + ["--ignored", "--exclude-standard"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return out.splitlines()


def real_ids_in(folder: Path) -> list[str]:
    return [
        str(p.relative_to(folder))
        for p in sorted(folder.rglob("*"))
        if p.is_file() and OLIST_ID.search(p.read_text(errors="ignore"))
    ]


def test_no_ignored_file_is_tracked():
    if not (ROOT / ".git").exists() and not os.environ.get("CI"):
        pytest.skip("not a git checkout")
    assert tracked_but_ignored(ROOT) == []


def test_force_added_ignored_files_are_caught(tmp_path):
    shutil.copy(ROOT / ".gitignore", tmp_path / ".gitignore")
    planted = [
        "data/raw/olist/olist_orders_dataset.csv",
        "data/warehouse/sga.duckdb",
        "downloads/brazilian-ecommerce.zip",
        "dbt/target/manifest.json",
        "dbt/.user.yml",
        ".env",
        ".envrc",
        "src/sga/__pycache__/cli.cpython-313.pyc",
    ]
    for path in [*planted, ".env.example", "tests/fixtures/orders.csv"]:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text("x")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "core.excludesFile=/dev/null", "add", "-f", "."],
        check=True,
    )
    assert sorted(tracked_but_ignored(tmp_path)) == sorted(planted)


def test_fixtures_hold_no_olist_ids():
    assert real_ids_in(FIXTURES) == []


def test_olist_id_detector_fires(tmp_path):
    (tmp_path / "ok.csv").write_text("seller_id\nseller_0001\n")
    (tmp_path / "bad.csv").write_text("seller_id\n0123456789abcdef0123456789abcdef\n")
    assert real_ids_in(tmp_path) == ["bad.csv"]
