"""Compute the figures of the story page from the published gold tables.

Usage: python -m monitor.story --tables data/dashboard      # writes them into site/index.html

The story is a snapshot: MONTH stays fixed, and its text quotes these figures. Changing MONTH
means rewriting the text.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import duckdb

MONTH = "2026-10-01"
YEAR_BEFORE = "2025-10-01"
# One large issuer reported thousands instead of reais until November 2023 and settled during the
# following months, so earlier amounts cannot be compared.
AMOUNTS_FROM = "2024-01-01"
MIRRORED_ISSUER = "CANAL COMPANHIA DE SECURITIZAÇÃO"

VIEW = """
create temp view reports as
select
    f.*,
    c.security_type,
    i.issuer_name,
    f.unpaid_91_180 + f.unpaid_181_360 + f.unpaid_over_360 as over_90,
    f.unpaid_amount + f.not_due_amount as portfolio
from '{tables}/fct_delinquency.parquet' as f
join '{tables}/dim_certificate.parquet' as c using (certificate_key)
join '{tables}/dim_issuer.parquet' as i on i.issuer_cnpj = f.issuer_cnpj
where f.reference_month <= date '{month}'
"""

QUERIES = {
    # Share of usable reports on alert, by month and security type.
    "share": """
        select strftime(reference_month, '%Y-%m') as month, security_type as type,
            count(is_on_alert) as usable, count(*) filter (where is_on_alert) as alerts
        from reports group by all order by 2, 1""",
    # CRA with and without the issuer whose reports show the same balance in two fields.
    "without_issuer": """
        select strftime(reference_month, '%Y-%m') as month,
            count(is_on_alert) as usable, count(*) filter (where is_on_alert) as alerts
        from reports
        where security_type = 'CRA' and issuer_name <> '{issuer}'
            and reference_month >= date '{amounts_from}'
        group by all order by 1""",
    "issuer_reports": """
        select strftime(reference_month, '%Y-%m') as month,
            count(*) filter (where is_on_alert) as alerts,
            round(sum(unpaid_amount) / 1e6, 1) as unpaid_mn,
            round(sum(not_due_amount) / 1e6, 1) as not_due_mn
        from reports
        where security_type = 'CRA' and issuer_name = '{issuer}'
            and reference_month >= date '2025-06-01'
        group by all order by 1""",
    "amounts": """
        select strftime(reference_month, '%Y-%m') as month,
            round(sum(over_90) / 1e6) as total_mn, round(max(over_90) / 1e6) as largest_mn
        from reports
        where security_type = 'CRA' and is_on_alert and reference_month >= date '{amounts_from}'
        group by all order by 1""",
    "issuers": """
        select issuer_name as name, count(is_on_alert) as usable,
            count(*) filter (where is_on_alert) as alerts,
            round(sum(over_90) filter (where is_on_alert) / 1e6) as amount_mn
        from reports
        where security_type = 'CRA' and reference_month = date '{month}'
        group by all having alerts > 0 order by alerts desc, amount_mn desc""",
    # Each issue on alert, by issuer: how much is overdue and what part of the portfolio it is.
    "issues": """
        select issuer_name as name, round(unpaid_over_90_ratio, 3) as share,
            round(over_90 / 1e6, 1) as amount_mn
        from reports
        where security_type = 'CRA' and reference_month = date '{month}' and is_on_alert
        order by over_90 desc""",
    # The month in which that issuer's alerts jumped: the two fields hold the same balance.
    "mirrored": """
        select count(*) as issues, round(sum(unpaid_amount) / 1e6) as unpaid_mn,
            round(sum(not_due_amount) / 1e6) as not_due_mn,
            count(*) filter (where unpaid_amount = not_due_amount) as identical
        from reports
        where security_type = 'CRA' and issuer_name = '{issuer}' and is_on_alert
            and reference_month = date '2025-09-01'""",
    "year_later": """
        select case
                when n.certificate_key is null then 'no_report'
                when n.is_on_alert is null then 'no_data'
                when n.is_on_alert then 'on_alert'
                when n.unpaid_ratio > 0.10 then 'still_unpaid'
                else 'below' end as outcome,
            count(*) as n, count(*) filter (where b.issuer_name = '{issuer}') as of_issuer
        from reports as b
        left join reports as n
            on n.certificate_key = b.certificate_key and n.reference_month = date '{month}'
        where b.security_type = 'CRA' and b.reference_month = date '{year_before}' and b.is_on_alert
        group by all order by n desc""",
    "facts": """
        with ranked as (
            select *, row_number() over (order by over_90 desc) as place
            from reports
            where security_type = 'CRA' and reference_month = date '{month}' and is_on_alert
        )
        select count(*) as alerts,
            (select count(is_on_alert) from reports where security_type = 'CRA'
                and reference_month = date '{month}') as usable,
            (select round(sum(portfolio) / 1e9) from reports where security_type = 'CRA'
                and reference_month = date '{month}' and no_ratio_reason is null) as portfolio_bn,
            count(*) filter (where unpaid_over_90_ratio >= 0.99) as whole_portfolio,
            round(sum(over_90) / 1e6) as total_mn,
            round(max(over_90) / 1e6) as largest_mn,
            round(sum(over_90) filter (where place <= 10) / 1e6) as top_ten_mn,
            (select count(*) from reports where security_type = 'CRA'
                and reference_month = date '{month}' and is_on_alert is null) as unusable,
            (select count(*) from reports where security_type = 'CRA'
                and reference_month = date '{month}' and is_on_alert is null
                and (coalesce(balance_overdue_amount, 0) > 0 or has_late_class)) as late_sign
        from ranked""",
    # Amounts that grew about a thousand times from one report to the next.
    "thousands": """
        with steps as (
            select reference_month, portfolio, lag(portfolio) over (
                partition by certificate_key order by reference_month) as previous
            from reports where security_type = 'CRA' and no_ratio_reason is null
        )
        select count(*) as certificates from steps
        where reference_month = date '2023-12-01' and portfolio / nullif(previous, 0)
            between 500 and 2000""",
}


def figures(tables: str) -> dict:
    names = {
        "tables": tables,
        "month": MONTH,
        "year_before": YEAR_BEFORE,
        "amounts_from": AMOUNTS_FROM,
        "issuer": MIRRORED_ISSUER,
    }
    db = duckdb.connect()
    db.execute(VIEW.format(**names))
    result = {"month": MONTH[:7]}
    for key, query in QUERIES.items():
        cursor = db.execute(query.format(**names))
        columns = [column[0] for column in cursor.description]
        result[key] = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    return result


def embed(page: str, data: dict) -> str:
    """Replace the content of the page's <script id="figures"> block."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pattern = r'(<script type="application/json" id="figures">).*?(</script>)'
    page, found = re.subn(pattern, lambda m: m[1] + text + m[2], page, flags=re.DOTALL)
    if found != 1:
        raise ValueError(f"expected one figures block in the page, found {found}")
    return page


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tables", default="data/dashboard")
    parser.add_argument("--page", type=Path, default=Path("site/index.html"))
    args = parser.parse_args()
    page = args.page.read_text(encoding="utf-8")
    args.page.write_text(embed(page, figures(args.tables)), encoding="utf-8", newline="\n")
    print(f"figures of {MONTH[:7]} written to {args.page}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
