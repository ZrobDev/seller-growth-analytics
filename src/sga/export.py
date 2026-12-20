"""sga export-sheet: publish the four marts to a Google Sheet.

Aggregates only, never an Olist row: the tabs are the marts, each grouped by channel, month or
cohort. Every run clears each tab and rewrites it, so a re-run gives the same sheet.
"""

import datetime
import json
import math
import os
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb
import httpx
import yaml
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import Request, Response
from google.oauth2 import service_account

from sga.download import SgaError
from sga.report import FOOT

API = "https://sheets.googleapis.com/v4/spreadsheets"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
MARTS = ("fct_funnel", "fct_seller_cohorts", "fct_mrr_movements", "fct_channel_unit_economics")
LICENCE = FOOT.replace("**", "").replace("`", "")
SECRETS_DIR = Path("/run/secrets")


def secret(name: str) -> str:
    """The file in /run/secrets wins over the env var; neither set is an error."""
    path = SECRETS_DIR / name.lower()
    value = path.read_text().strip() if path.is_file() else os.environ.get(name, "").strip()
    if not value:
        raise SgaError(f"{name} is required (file {path} or env {name})")
    return value


class _HttpxResponse(Response):
    def __init__(self, r: httpx.Response) -> None:
        self._r = r

    status = property(lambda self: self._r.status_code)
    headers = property(lambda self: self._r.headers)
    data = property(lambda self: self._r.content)


class _HttpxRequest(Request):
    """google-auth's transport interface over httpx, so no `requests` dependency."""

    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def __call__(
        self,
        url: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: dict | None = None,
        timeout: float | None = None,
        **kwargs: object,
    ) -> _HttpxResponse:
        # httpx reads an explicit None as "no timeout", so fall back to the client's 30 s.
        t = httpx.USE_CLIENT_DEFAULT if timeout is None else timeout
        try:
            r = self.client.request(method, url, content=body, headers=headers, timeout=t)
        except httpx.HTTPError as e:
            raise TransportError(e) from e
        return _HttpxResponse(r)


def access_token(sa_json: str, client: httpx.Client) -> str:
    try:
        info = json.loads(sa_json)
        creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        creds.refresh(_HttpxRequest(client))
    except (ValueError, GoogleAuthError) as e:
        # The message names the failure, never the key: from_service_account_info and the
        # token endpoint do not echo the private key.
        raise SgaError(f"Google service account auth failed: {type(e).__name__}: {e}") from e
    return creds.token


def _cell(v: object) -> object:
    if v is None:
        return ""
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        v = float(v)
    if isinstance(v, float) and not math.isfinite(v):
        return ""  # NaN/inf is not valid JSON; the API would reject it after the clear
    return v


def build_tabs(db: Path, metrics: Path, sha: str, now: str) -> dict[str, list[list]]:
    """Tab name -> rows. Row 1 credits Olist, row 2 is the header, each metric column marked
    real or modeled from metrics.yml."""
    kinds = {
        (m["model"], m["column"]): m["kind"] for m in yaml.safe_load(metrics.read_text())["metrics"]
    }
    tabs: dict[str, list[list]] = {}
    con = duckdb.connect(str(db), read_only=True)
    try:
        for t in MARTS:
            rel = con.sql(f"select * from marts.{t}")
            header = [
                f"{c} ({kinds[(f'marts.{t}', c)]})" if (f"marts.{t}", c) in kinds else c
                for c in rel.columns
            ]
            tabs[t] = [[LICENCE], header, *([_cell(v) for v in r] for r in rel.fetchall())]
    finally:
        con.close()
    tabs["About"] = [
        ["Seller growth analytics: marts export"],
        ["Commit", sha],
        ["Exported at (UTC)", now],
        ["Licence", LICENCE],
        ["Definitions", "metrics.yml in github.com/ZrobDev/seller-growth-analytics"],
    ]
    return tabs


def _call(client: httpx.Client, method: str, sheet_id: str, suffix: str, token: str, **kw) -> dict:
    """One Sheets API call; errors name the endpoint, never the sheet ID."""
    where = f"Sheets API {method} {suffix or 'metadata'}"
    try:
        r = client.request(
            method, f"{API}/{sheet_id}{suffix}", headers={"Authorization": f"Bearer {token}"}, **kw
        )
    except httpx.HTTPError as e:
        raise SgaError(f"{where}: {type(e).__name__}") from e
    if r.is_error:
        raise SgaError(f"{where}: HTTP {r.status_code}")
    return r.json()


def write_tabs(
    client: httpx.Client, sheet_id: str, token: str, tabs: dict[str, list[list]]
) -> None:
    meta = _call(client, "GET", sheet_id, "", token, params={"fields": "sheets.properties.title"})
    have = {s["properties"]["title"] for s in meta.get("sheets", [])}
    missing = [t for t in tabs if t not in have]
    if missing:
        add = [{"addSheet": {"properties": {"title": t}}} for t in missing]
        _call(client, "POST", sheet_id, ":batchUpdate", token, json={"requests": add})
    _call(client, "POST", sheet_id, "/values:batchClear", token, json={"ranges": list(tabs)})
    data = [{"range": f"{t}!A1", "values": rows} for t, rows in tabs.items()]
    body = {"valueInputOption": "RAW", "data": data}
    _call(client, "POST", sheet_id, "/values:batchUpdate", token, json=body)


def export_sheet(sha: str, client: httpx.Client | None = None) -> None:
    sa_json, sheet_id = secret("GOOGLE_SERVICE_ACCOUNT_JSON"), secret("SGA_SHEET_ID")
    db = Path(os.environ.get("SGA_DUCKDB_PATH") or "data/warehouse/sga.duckdb")
    if not db.is_file():
        raise SgaError(f"warehouse not found at {db}: run sga load and dbt build first")
    now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M")
    try:
        tabs = build_tabs(db, Path("metrics.yml"), sha, now)
    except duckdb.Error as e:
        raise SgaError(f"marts not readable in {db}: {type(e).__name__}") from e
    with client or httpx.Client(timeout=30) as c:
        write_tabs(c, sheet_id, access_token(sa_json, c), tabs)
    print(f"exported {len(tabs)} tabs to sheet {sheet_id[:6]}…")
