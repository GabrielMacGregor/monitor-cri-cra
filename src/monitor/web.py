"""Write the data of the web dashboard, from the tables the Power BI report reads.

Usage: python -m monitor.web      # data/dashboard/*.parquet -> site/dashboard/data.json

It also writes latest.json beside it: the story page reads it to tell readers about newer months.

The page applies the same rules as the measures in powerbi/. Issue names stay out because many of
them name the debtor; issues are identified by code.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb

MOVEMENTS = (
    "entered",
    "stayed",
    "returned",
    "first_seen",
    "left",
    "still_unpaid",
    "no_usable_report",
)

REPORTS = """
select strftime(f.reference_month, '%Y-%m') as month, f.issuer_cnpj, c.security_type,
    count(*) as reports,
    count(f.is_on_alert) as usable,
    count(*) filter (where f.is_on_alert is null
        and (coalesce(f.balance_overdue_amount, 0) > 0 or f.has_late_class)) as late_sign
from '{tables}/fct_delinquency.parquet' as f
join '{tables}/dim_certificate.parquet' as c using (certificate_key)
join '{tables}/dim_month.parquet' as m using (reference_month)
where m.is_complete
group by all order by all
"""

ALERTS = """
select strftime(a.reference_month, '%Y-%m') as month, a.issuer_cnpj, c.security_type,
    c.certificate_code, a.movement, round(a.unpaid_over_90 / 1e6, 4) as amount,
    round(a.unpaid_over_90_ratio, 4) as share,
    strftime(a.alert_started_month, '%Y-%m') as since, a.start_is_known
from '{tables}/fct_alert_movements.parquet' as a
join '{tables}/dim_certificate.parquet' as c using (certificate_key)
join '{tables}/dim_month.parquet' as m using (reference_month)
where m.is_complete
order by month, amount desc, c.certificate_key
"""


def build(tables: str, checked: str | None) -> dict:
    db = duckdb.connect()

    def rows(query: str) -> list[tuple]:
        return db.execute(query.format(tables=tables)).fetchall()

    months = rows(
        "select strftime(reference_month, '%Y-%m'), is_latest_complete "
        "from '{tables}/dim_month.parquet' where is_complete order by 1"
    )
    issuers = rows("select issuer_cnpj, issuer_name from '{tables}/dim_issuer.parquet' order by 2")
    month_at = {month: i for i, (month, _) in enumerate(months)}
    issuer_at = {cnpj: i for i, (cnpj, _) in enumerate(issuers)}
    return {
        "checked": checked,
        "latest": next(month for month, is_latest in months if is_latest),
        "months": [month for month, _ in months],
        "issuers": [name for _, name in issuers],
        "movements": MOVEMENTS,
        # month, issuer, type, reports, usable, unusable with a late sign
        "reports": [
            [month_at[month], issuer_at[cnpj], *rest] for month, cnpj, *rest in rows(REPORTS)
        ],
        # month, issuer, type, code, movement, R$ million, share, since, whether the start is known
        "alerts": [
            [
                month_at[month],
                issuer_at[cnpj],
                kind,
                code,
                MOVEMENTS.index(movement),
                amount,
                share,
                since,
                int(known),
            ]
            for month, cnpj, kind, code, movement, amount, share, since, known in rows(ALERTS)
        ],
    }


def last_check(manifest: Path) -> str | None:
    """Day of the last collection, from the manifest."""
    if not manifest.exists():
        return None
    day = json.loads(manifest.read_text(encoding="utf-8").splitlines()[-1])["run_id"][:8]
    return f"{day[:4]}-{day[4:6]}-{day[6:]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tables", default="data/dashboard")
    parser.add_argument("--manifest", type=Path, default=Path("data/manifest.jsonl"))
    parser.add_argument("--target", type=Path, default=Path("site/dashboard/data.json"))
    args = parser.parse_args()
    data = build(args.tables, last_check(args.manifest))
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    args.target.write_text(text, encoding="utf-8", newline="\n")
    latest = json.dumps({"latest": data["latest"]})
    args.target.with_name("latest.json").write_text(latest, encoding="utf-8", newline="\n")
    print(f"{len(data['months'])} months to {data['latest']}, {len(data['alerts']):,} alert rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
