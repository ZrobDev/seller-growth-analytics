import hashlib
import http.server
import io
import json
import threading
import zipfile

import pytest

from sga.cli import main
from sga.download import SgaError, download_all

SLUG = "owner/synthetic-set"
TOKEN = "FAKE-TEST-CREDENTIAL"  # synthetic, distinctive in captured output
CSVS = {"a.csv": b"id,v\nseller_0001,1\n", "b.csv": b"id\nseller_0002\n"}


def make_zip(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in members.items():
            z.writestr(n, d)
    return buf.getvalue()


@pytest.fixture
def server():
    seen = {"A": [], "B": []}
    state = {"zip": make_zip(CSVS), "status": 200}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/start/"):
                seen["A"].append(self.headers.get("Authorization"))
                if state["status"] != 200:
                    self.send_response(state["status"])
                    self.end_headers()
                    return
                self.send_response(302)
                self.send_header("Location", "/store/blob")
                self.end_headers()
            else:
                seen["B"].append(self.headers.get("Authorization"))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(state["zip"])

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{srv.server_port}/start"
    state["seen"] = seen
    yield state
    srv.shutdown()
    srv.server_close()


def write_lock(path, files=None):
    path.write_text(json.dumps({SLUG: {"version": 2, "files": files or {}}}))


def sha(b):
    return hashlib.sha256(b).hexdigest()


GOOD = {n: sha(d) for n, d in CSVS.items()}


def run(tmp_path, server, **kw):
    return download_all(tmp_path / "lock.json", tmp_path / "data", base_url=server["url"], **kw)


def test_token_not_forwarded_on_redirect(tmp_path, server, monkeypatch):
    write_lock(tmp_path / "lock.json")
    monkeypatch.setenv("KAGGLE_API_TOKEN", TOKEN)
    run(tmp_path, server, write_lock=True)
    assert server["seen"] == {"A": [f"Bearer {TOKEN}"], "B": [None]}


def test_anonymous_sends_no_auth(tmp_path, server, monkeypatch):
    write_lock(tmp_path / "lock.json")
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    run(tmp_path, server, write_lock=True)
    assert server["seen"] == {"A": [None], "B": [None]}


def test_write_lock_then_verify_then_skip(tmp_path, server, capsys):
    write_lock(tmp_path / "lock.json")
    run(tmp_path, server, write_lock=True)
    lock = (tmp_path / "lock.json").read_text()
    assert json.loads(lock)[SLUG] == {"version": 2, "files": GOOD}
    assert lock.endswith("\n") and '  "' in lock
    import shutil

    shutil.rmtree(tmp_path / "data")
    run(tmp_path, server)
    assert (tmp_path / "data/raw/synthetic-set/a.csv").read_bytes() == CSVS["a.csv"]
    assert not [p for p in (tmp_path / "data").iterdir() if p.name.startswith(".tmp")]
    n = len(server["seen"]["A"])
    run(tmp_path, server)
    assert len(server["seen"]["A"]) == n
    assert "verified, skipped" in capsys.readouterr().out


@pytest.mark.parametrize(
    "lock_files, zip_files",
    [
        ({}, CSVS),
        ({**GOOD, "a.csv": "0" * 64}, CSVS),
        ({"a.csv": GOOD["a.csv"]}, CSVS),
        ({**GOOD, "c.csv": "1" * 64}, CSVS),
    ],
    ids=["empty-lock", "mismatch", "extra", "missing"],
)
def test_fail_closed(tmp_path, server, lock_files, zip_files):
    write_lock(tmp_path / "lock.json", lock_files)
    server["zip"] = make_zip(zip_files)
    with pytest.raises(SgaError):
        run(tmp_path, server)
    assert not (tmp_path / "data/raw/synthetic-set").exists()


def test_cli_exit_1_on_empty_lock(tmp_path, capsys):
    write_lock(tmp_path / "lock.json")
    argv = ["download", "--data-dir", str(tmp_path / "data"), "--lock", str(tmp_path / "lock.json")]
    assert main(argv) == 1
    assert capsys.readouterr().err.startswith("error:")


def test_zip_slip_rejected(tmp_path, server):
    write_lock(tmp_path / "lock.json")
    server["zip"] = make_zip({"../evil.csv": b"x\n"})
    with pytest.raises(SgaError, match="unsafe"):
        run(tmp_path, server, write_lock=True)
    assert not (tmp_path / "evil.csv").exists()
    assert not (tmp_path / "data/raw/synthetic-set").exists()


def test_token_not_in_output_on_404(tmp_path, server, monkeypatch, capfd):
    write_lock(tmp_path / "lock.json")
    server["status"] = 404
    monkeypatch.setenv("KAGGLE_API_TOKEN", TOKEN)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SgaError) as ei:
        run(tmp_path, server, write_lock=True)
    assert SLUG in str(ei.value) and "2" in str(ei.value) and TOKEN not in str(ei.value)
    out = capfd.readouterr()
    assert TOKEN not in out.out + out.err


@pytest.mark.parametrize(
    "body",
    ["{}", json.dumps({"o/..": {"version": 2, "files": {}}}), json.dumps({SLUG: {"files": {}}})],
    ids=["empty", "dotdot-slug", "no-version"],
)
def test_bad_lock_rejected(tmp_path, server, body):
    (tmp_path / "lock.json").write_text(body)
    with pytest.raises(SgaError):
        run(tmp_path, server)
    assert server["seen"] == {"A": [], "B": []}


def test_dotdot_slug_rejected_before_any_io(tmp_path, server):
    # Pinned files and --write-lock, so only the slug check stands between `o/..` and data/.
    (tmp_path / "lock.json").write_text(json.dumps({"o/..": {"version": 2, "files": GOOD}}))
    sentinel = tmp_path / "data" / "warehouse" / "keep.txt"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text("x")
    with pytest.raises(SgaError, match="invalid dataset slug"):
        run(tmp_path, server, write_lock=True)
    assert server["seen"] == {"A": [], "B": []}
    assert sentinel.read_text() == "x"


def test_failed_download_leaves_existing_target_untouched(tmp_path, server):
    write_lock(tmp_path / "lock.json", GOOD)
    target = tmp_path / "data/raw/synthetic-set"
    target.mkdir(parents=True)
    (target / "a.csv").write_bytes(CSVS["a.csv"])
    (target / "b.csv").write_bytes(b"tampered\n")  # hash differs, so the skip does not fire
    server["zip"] = make_zip({**CSVS, "b.csv": b"also wrong\n"})
    with pytest.raises(SgaError, match="mismatch b.csv"):
        run(tmp_path, server)
    assert (target / "a.csv").read_bytes() == CSVS["a.csv"]
    assert (target / "b.csv").read_bytes() == b"tampered\n"
    assert not [p for p in (tmp_path / "data").iterdir() if p.name.startswith(".tmp-")]


def test_good_download_replaces_existing_target(tmp_path, server):
    write_lock(tmp_path / "lock.json", GOOD)
    target = tmp_path / "data/raw/synthetic-set"
    target.mkdir(parents=True)
    (target / "stale.csv").write_bytes(b"old\n")
    run(tmp_path, server)
    assert sorted(p.name for p in target.iterdir()) == ["a.csv", "b.csv"]
    assert not [p for p in (tmp_path / "data").iterdir() if p.name.startswith(".tmp-")]
