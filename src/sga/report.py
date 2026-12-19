"""sga report: a Markdown summary of the built warehouse for a PR's Artifacts tab.

Aggregates only, never an Olist row: every query reads a mart, and every mart is grouped by
channel, month or cohort.
"""

import json
import os
from collections import Counter
from pathlib import Path

import duckdb

FOOT = (
    "Aggregates of Olist data (© Olist, CC BY-NC-SA 4.0, non-commercial; not affiliated with "
    "Olist). Spend and billing are **modeled** (`assumptions/`); everything else is real Olist "
    "behaviour. Definitions: `metrics.yml`."
)


def md_table(header: list[str], rows: list[tuple]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join("" if v is None else str(v) for v in r) + " |" for r in rows]
    return out


def dbt_summary(run_results: Path) -> str:
    try:
        results = json.loads(run_results.read_text())["results"]
    except (OSError, ValueError, KeyError) as e:
        return f"dbt results not found ({type(e).__name__}): the build did not finish."
    counts = Counter(r["status"] for r in results)
    return "dbt build: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))


def marts_section(db: Path) -> list[str]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        mqls, closed, first_sale, retained = con.sql(
            "select sum(mqls), sum(closed_deals), sum(first_sale_deals), sum(retained_deals) "
            "from marts.fct_funnel"
        ).fetchone()
        mrr = con.sql(
            "select strftime(month, '%Y-%m'), round(ending_mrr), round(arr), subscribed_sellers, "
            "round(nrr, 3) from marts.fct_mrr_movements order by month desc limit 1"
        ).fetchall()
        econ = con.sql(
            "select channel, mqls, closed_deals, round(cac_brl), round(ltv_brl), "
            "round(ltv_to_cac, 2), round(payback_months, 1), churn_source "
            "from marts.fct_channel_unit_economics order by channel"
        ).fetchall()
        counts = [
            (t, con.sql(f"select count(*) from marts.{t}").fetchone()[0])
            for (t,) in con.sql(
                "select table_name from information_schema.tables "
                "where table_schema = 'marts' order by 1"
            ).fetchall()
        ]
    finally:
        con.close()
    return [
        "## Funnel (real)",
        "",
        *md_table(
            ["MQLs", "closed deals", "first sale", "retained"],
            [(mqls, closed, first_sale, retained)],
        ),
        "",
        "## MRR, latest month (modeled billing)",
        "",
        *md_table(["month", "ending MRR (BRL)", "ARR (BRL)", "subscribed sellers", "NRR"], mrr),
        "",
        "## Unit economics by channel (modeled spend and billing)",
        "",
        *md_table(
            ["channel", "MQLs", "closed", "CAC", "LTV", "LTV/CAC", "payback (mo)", "churn"],
            econ,
        ),
        "",
        "## Mart row counts",
        "",
        *md_table(["mart", "rows"], counts),
    ]


def build_report(db: Path, run_results: Path, sha: str) -> str:
    lines = ["# Warehouse report", "", f"Commit `{sha[:7]}`. {dbt_summary(run_results)}", ""]
    try:
        lines += marts_section(db)
    except duckdb.Error as e:
        lines += [f"Marts not available: {type(e).__name__}. See the CI log."]
    return "\n".join([*lines, "", "---", FOOT, ""])


def write_report(out: Path, run_results: Path, sha: str) -> None:
    db = Path(os.environ.get("SGA_DUCKDB_PATH") or "data/warehouse/sga.duckdb")
    out.write_text(build_report(db, run_results, sha))
