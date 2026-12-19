import json

import duckdb

from sga.cli import main
from sga.report import build_report

MARTS = """
create schema marts;
create table marts.fct_funnel as select * from (values
  ('2018-01-01'::date, 'channel_a', 10, 3, 3, 2, 2, 1),
  ('2018-02-01'::date, 'channel_b', 5, 1, 1, 1, 1, 0)
) t(mql_month, origin, mqls, closed_deals, first_sale_eligible_deals, first_sale_deals,
    retained_eligible_deals, retained_deals);
create table marts.fct_mrr_movements as select * from (values
  ('2018-01-01'::date, 100.0, 1200.0, 4, 1.0),
  ('2018-02-01'::date, 150.4, 1804.8, 5, 1.5)
) t(month, ending_mrr, arr, subscribed_sellers, nrr);
create table marts.fct_channel_unit_economics as select * from (values
  ('channel_a', 10, 3, 40.0, 900.0, 22.5, 4.0, 'pooled')
) t(channel, mqls, closed_deals, cac_brl, ltv_brl, ltv_to_cac, payback_months, churn_source);
"""


def test_report_sums_marts_counts_dbt_statuses_and_credits_olist(tmp_path):
    db = tmp_path / "w.duckdb"
    with duckdb.connect(str(db)) as con:
        con.execute(MARTS)
    rr = tmp_path / "run_results.json"
    rr.write_text(json.dumps({"results": [{"status": "pass"}] * 3 + [{"status": "fail"}]}))

    md = build_report(db, rr, "abcdef1234")

    assert "Commit `abcdef1`. dbt build: fail 1, pass 3" in md
    assert "| 15 | 4 | 3 | 1 |" in md  # funnel totals summed across months and channels
    assert "| 2018-02 | 150 | 1805 | 5 | 1.5 |" in md  # latest month only
    assert "| channel_a | 10 | 3 | 40 | 900 | 22.5 | 4.0 | pooled |" in md
    assert "| fct_funnel | 2 |" in md
    assert "CC BY-NC-SA 4.0" in md and "**modeled**" in md


def test_report_still_written_when_the_build_did_not_finish(tmp_path, monkeypatch):
    monkeypatch.setenv("SGA_DUCKDB_PATH", str(tmp_path / "missing.duckdb"))
    out = tmp_path / "report.md"
    rc = main(["report", "--out", str(out), "--run-results", str(tmp_path / "none.json")])
    md = out.read_text()
    assert rc == 0
    assert "dbt results not found" in md and "Marts not available" in md
    assert "CC BY-NC-SA 4.0" in md
