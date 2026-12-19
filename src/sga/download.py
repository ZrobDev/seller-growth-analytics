"""Download the pinned Kaggle datasets and verify them against SOURCES.lock."""

import hashlib
import json
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

BASE_URL = "https://www.kaggle.com/api/v1/datasets/download"
SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_-]+$")


class SgaError(Exception):
    """Expected failure: printed as one line, exit 1."""


def read_lock(path: str | Path) -> dict:
    """Read SOURCES.lock and validate its shape (fail closed on anything odd)."""
    try:
        lock = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise SgaError(f"cannot read lock {path}: {e}") from e
    if not isinstance(lock, dict) or not lock:
        raise SgaError(f"lock {path} must be a non-empty mapping of datasets")
    for slug, entry in lock.items():
        if not SLUG_RE.match(slug) or slug.split("/")[-1] in (".", ".."):
            raise SgaError(f"lock {path}: invalid dataset slug {slug!r}")
        version = entry.get("version") if isinstance(entry, dict) else None
        if (
            not isinstance(version, int)
            or isinstance(version, bool)
            or not isinstance(entry.get("files"), dict)
        ):
            raise SgaError(f"lock {path}: {slug} needs an int `version` and a `files` mapping")
    return lock


def dataset_dir(data_dir: str | Path, slug: str) -> Path:
    return Path(data_dir) / "raw" / slug.split("/")[-1]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_dir(d: Path) -> dict[str, str] | None:
    return (
        {p.name: sha256_file(p) for p in sorted(d.iterdir()) if p.is_file()} if d.is_dir() else None
    )


def fetch(slug: str, version: int, base_url: str, dest: Path) -> None:
    """Stream the dataset zip to `dest`. The token goes only to the first host."""
    req = urllib.request.Request(f"{base_url}/{slug}?datasetVersionNumber={version}")
    token = os.environ.get("KAGGLE_API_TOKEN", "")
    if token:
        # Bearer format is unverified against Kaggle docs; anonymous download is the default path.
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
            shutil.copyfileobj(resp, out)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise SgaError(f"{slug} version {version} not found (HTTP 404)") from None
        raise SgaError(f"download of {slug} version {version} failed (HTTP {e.code})") from None
    except (urllib.error.URLError, OSError) as e:
        raise SgaError(f"download of {slug} version {version} failed: {e}") from None


def extract_csvs(zip_path: Path, out_dir: Path) -> dict[str, str]:
    """Extract only plain-basename .csv members; return {name: sha256}."""
    hashes = {}
    try:
        zf = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile:
        raise SgaError("downloaded file is not a zip") from None
    with zf:
        for name in zf.namelist():
            if "/" in name or "\\" in name or ".." in name or os.path.isabs(name):
                raise SgaError(f"unsafe zip member rejected: {name!r}")
            if not name.endswith(".csv"):
                continue
            h = hashlib.sha256()
            with zf.open(name) as src, open(Path(out_dir) / name, "wb") as dst:
                for chunk in iter(lambda: src.read(1 << 20), b""):
                    h.update(chunk)
                    dst.write(chunk)
            hashes[name] = h.hexdigest()
    return hashes


def diff_files(locked: dict, got: dict) -> list[str]:
    bad = [f"missing {n}" for n in sorted(locked.keys() - got.keys())]
    bad += [f"extra {n}" for n in sorted(got.keys() - locked.keys())]
    bad += [f"mismatch {n}" for n in sorted(locked.keys() & got.keys()) if locked[n] != got[n]]
    return bad


def download_all(
    lock_path: str | Path = "SOURCES.lock",
    data_dir: str | Path = "data",
    dataset: str | None = None,
    write_lock: bool = False,
    base_url: str = BASE_URL,
) -> None:
    lock = read_lock(lock_path)
    slugs = [dataset] if dataset else list(lock)
    for slug in slugs:
        if slug not in lock:
            raise SgaError(f"{slug} is not in {lock_path}")
        if not write_lock and not lock[slug]["files"]:
            raise SgaError(
                f"{slug}: no files pinned in {lock_path}; the maintainer runs --write-lock"
            )
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    written = []
    for slug in slugs:
        entry, target = lock[slug], dataset_dir(data_dir, slug)
        if not write_lock and hash_dir(target) == entry["files"]:
            print(f"{slug}: verified, skipped")
            continue
        tmp = Path(tempfile.mkdtemp(dir=data_dir, prefix=".tmp-"))
        try:
            fetch(slug, entry["version"], base_url, tmp / "dataset.zip")
            (tmp / "csv").mkdir()
            got = extract_csvs(tmp / "dataset.zip", tmp / "csv")
            if write_lock:
                entry["files"] = got
                written.append(slug)
            elif bad := diff_files(entry["files"], got):
                raise SgaError(f"{slug}: verification failed: {', '.join(bad)}")
            try:  # old folder moves into tmp (removed below): the target is never half-written
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    os.replace(target, tmp / "old")
                os.replace(tmp / "csv", target)
            except OSError as e:
                raise SgaError(f"{slug}: could not install files into {target}: {e}") from None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print(f"{slug}: downloaded {len(got)} files")
    if write_lock:
        Path(lock_path).write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        print("wrote lock for: " + ", ".join(written))
