import json
from pathlib import Path

import duckdb
import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from sga.cli import main
from sga.download import SgaError
from sga.export import MARTS, access_token, build_tabs, write_tabs

METRICS = Path(__file__).parent.parent / "metrics.yml"

# Synthetic marts plus a raw table whose sentinel must never reach the sheet.
WAREHOUSE = """
create schema marts;
create schema raw;
create table raw.sellers as select 'seller_0001' as seller_id;
create table marts.fct_funnel as select * from (values
  ('2018-01-01'::date, 'channel_a', 10)) t(mql_month, origin, mqls);
create table marts.fct_seller_cohorts as select * from (values
  ('2018-01-01'::date, 4)) t(cohort_month, cohort_sellers);
create table marts.fct_mrr_movements as select * from (values
  ('2018-01-01'::date, 150.5::decimal(10, 2))) t(month, ending_mrr);
create table marts.fct_channel_unit_economics as select * from (values
  ('channel_a', 40.0, null, 'inf'::double)) t(channel, cac_brl, payback_months, ltv_to_cac);
"""


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "w.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute(WAREHOUSE)
    return path


def fake_sheets(existing_tabs):
    """A Sheets API stand-in that records each call in order."""
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["Authorization"] == "Bearer tok"
        body = json.loads(req.content) if req.content else None
        calls.append((req.method, req.url.path.split("/spreadsheets/")[1], body))
        if req.method == "GET":
            return httpx.Response(
                200, json={"sheets": [{"properties": {"title": t}} for t in existing_tabs]}
            )
        return httpx.Response(200, json={})

    return calls, httpx.Client(transport=httpx.MockTransport(handler))


def test_tabs_are_marts_only_credit_olist_and_mark_modeled_columns(db):
    tabs = build_tabs(db, METRICS, "abc1234", "2026-12-19 12:00")

    assert list(tabs) == [*MARTS, "About"]
    assert "seller_0001" not in json.dumps(tabs)  # raw schema never read
    for t in MARTS:
        assert "CC BY-NC-SA 4.0" in tabs[t][0][0] and "**" not in tabs[t][0][0]
    assert tabs["fct_funnel"][1] == ["mql_month", "origin", "mqls (real)"]
    assert tabs["fct_funnel"][2] == ["2018-01-01", "channel_a", 10]
    assert tabs["fct_mrr_movements"][2] == ["2018-01-01", 150.5]  # Decimal made JSON-safe
    assert tabs["fct_channel_unit_economics"][1][1] == "cac_brl (modeled)"
    assert tabs["fct_channel_unit_economics"][2][2:] == ["", ""]  # null and inf cells
    assert ["Commit", "abc1234"] in tabs["About"]


def test_write_adds_missing_tabs_then_clears_before_writing(db):
    tabs = build_tabs(db, METRICS, "abc1234", "now")
    calls, client = fake_sheets(existing_tabs=["fct_funnel", "Sheet1"])

    write_tabs(client, "sheet123", "tok", tabs)

    assert [(m, p) for m, p, _ in calls] == [
        ("GET", "sheet123"),
        ("POST", "sheet123:batchUpdate"),
        ("POST", "sheet123/values:batchClear"),
        ("POST", "sheet123/values:batchUpdate"),
    ]
    added = [r["addSheet"]["properties"]["title"] for r in calls[1][2]["requests"]]
    assert added == [t for t in tabs if t != "fct_funnel"]
    assert calls[2][2]["ranges"] == list(tabs)
    written = calls[3][2]
    assert written["valueInputOption"] == "RAW"
    assert [d["range"] for d in written["data"]] == [f"{t}!A1" for t in tabs]


def test_write_skips_add_when_every_tab_exists(db):
    tabs = build_tabs(db, METRICS, "abc1234", "now")
    calls, client = fake_sheets(existing_tabs=list(tabs))

    write_tabs(client, "sheet123", "tok", tabs)

    assert [p for _, p, _ in calls] == [
        "sheet123",
        "sheet123/values:batchClear",
        "sheet123/values:batchUpdate",
    ]


def test_service_account_token_comes_through_the_httpx_transport():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    sa = {
        "type": "service_account",
        "client_email": "export@example.iam.gserviceaccount.com",
        "private_key": pem,
        "token_uri": "https://oauth2.example/token",
    }
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, str(req.url), req.content, req.extensions["timeout"]))
        return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})

    client = httpx.Client(transport=httpx.MockTransport(handler), timeout=30)

    assert access_token(json.dumps(sa), client) == "tok"
    assert seen[0][3]["read"] == 30  # client timeout kept, not disabled by google-auth's None
    assert seen[0][:2] == ("POST", "https://oauth2.example/token")
    assert b"jwt-bearer" in seen[0][2]


@pytest.mark.parametrize("unset", ["GOOGLE_SERVICE_ACCOUNT_JSON", "SGA_SHEET_ID"])
def test_missing_or_empty_credential_exits_1(monkeypatch, tmp_path, capsys, unset):
    monkeypatch.setattr("sga.export.SECRETS_DIR", tmp_path)  # no /run/secrets files
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_JSON", "{}")
    monkeypatch.setenv("SGA_SHEET_ID", "sheet123")
    monkeypatch.setenv(unset, "  ")

    assert main(["export-sheet"]) == 1
    assert f"{unset} is required" in capsys.readouterr().err


def test_network_failure_is_an_sga_error_without_the_sheet_id(db):
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(SgaError) as e:
        write_tabs(client, "secret_sheet_123", "tok", build_tabs(db, METRICS, "abc", "now"))
    assert "ConnectError" in str(e.value) and "secret_sheet_123" not in str(e.value)
