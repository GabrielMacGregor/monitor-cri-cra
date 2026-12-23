# Modeling decisions

Figures come from the files collected on 22 December 2026.

## Unpaid receivables are the delinquency signal

Each report carries three signs of late payment: unpaid receivables (`Nao_Pagos`), overdue
receivables on the balance sheet (`Creditos_Vencidos`) and the status of each class (`Situacao`).
They often disagree. In the 2025 and 2026 CRI reports, 11,166 show at least one and only 1,859
show all three.

Unpaid receivables come first because they are the only one split by days late, which separates a
20-day delay from one of more than a year. The other two stay in the fact table as checks:
`disagrees_with_balance` and `has_late_class`. CVM's data dictionary leaves the description of
these fields blank, so their meaning is inferred from their names.

## CRI starts in July 2022

CVM changed the CRI form that month. Earlier reports have a similar field in another table
(`Creditos_Vinculados_Inadimplentes`), but no month has both, so there is no way to check that they
measure the same thing. Joining them could create a jump that never happened. CRA reports have the
field since 2019.

## A certificate is its type plus its code

- 574 CRI and 69 CRA codes appear under two or more issuers. Their months never overlap, and the
  issue date matches in 541 and 68 of them, so they are treated as transfers. A test fails if two
  issuers ever report the same certificate in the same month.
- One code, `BRRBRACRICE8`, belongs to both a CRI and a CRA, which are different issues. That is
  why the key includes the type.

## Revisions come from the content, not only the version number

`int_report_versions` compares each report with the previous copy. A new version is recorded, and
so are figures that change without one or change back. `fct_restatements` is empty until CVM
replaces a report after the first collection.

## Bad figures are marked, not fixed

- The unpaid ratio is empty when an amount is negative or there is no portfolio. Showing 0% would
  read as "everything is paid".
- One CRI report has bands that do not add up to its own total (`bands_match_total`).
- Reports without a usable certificate code are left out.
- The total value of an issue is not used yet: one CRA was filed as BRL 340 billion.

## An alert is more than 10% of the portfolio unpaid for over 90 days

Four rules were compared by what happened six months after an issue crossed each limit, for
crossings between the start of each series and April 2026:

| Rule | Crossings | More than 5% unpaid | 5% or less unpaid | No usable report |
|---|---|---|---|---|
| Any delay, above 5% | 751 | 52% | 33% | 15% |
| Any delay, above 10% | 673 | 54% | 30% | 16% |
| Over 90 days, above 5% | 555 | 63% | 24% | 13% |
| **Over 90 days, above 10%** | **478** | **67%** | **18%** | **15%** |

The chosen rule is the one most often followed by lasting delays. The cost is a later warning. The
limit is the `alert_limit` variable in `transform/dbt_project.yml`.

How to read `fct_alerts`:

- Only `below_limit` means the share went back down. An issue that stops reporting or is left
  without a portfolio has its own status, because neither shows that the debt was paid.
- One in five alerts is gone in the next report. `is_confirmed` marks those that lasted longer.
- `start_is_known` is false when the first usable report was already over the limit, so the real
  start may be earlier.
- An alert describes what the issuer reported. It is not a default, a rating or investment advice.

## The dashboard shows the latest complete month

Issuers file over several weeks, so the newest month is partial: November 2026 had 381 reports on 22
December, against 3,062 for October. A month counts as complete when it has at least 90% of the
previous month's reports. Partial months are left out of the page, because the missing reports would
look like alerts that ended.

`fct_alert_movements` has one row per certificate and month, so the figures add up from one month to
the next: 206 on alert in September, plus 15 that entered and 8 that returned, minus 12 back under
the limit and 15 without a usable report, gives 202 in October. A dbt test checks this for every
month.

Issuers spell their own name in several ways, so the page uses the most common spelling of the last
12 months. Three typos of "Securitizadora" and one of "S.A." are corrected in `dim_issuer`.

In the list of issues on alert, "≤ 2022-07" means that the first usable report was already over the
limit, so the alert may have started earlier. In October 2026 that is the case for 21 of the 202
alerts, and 17 of those start in July 2022, the first month of the CRI series.

## Issuers are compared by number of issues, not by amount

The "Alerts by issuer" page divides the issues on alert by the reports with a usable figure. Weighing
them by portfolio value would let a filing mistake decide the ranking: in August 2025 the reported
portfolios add up to BRL 16,953 billion, against about BRL 420 billion in the months before, because
dozens of certificates were filed with about BRL 435 billion each.

- **Reports without a usable figure have their own column.** They stay out of the share, and an issuer
  with many of them has a share that says less: 60 of the 111 reports of one issuer in October 2026
  have no portfolio.
- **An unusable report can still show late payment.** In October 2026, 66 of the 233 have overdue
  receivables on the balance sheet or a class in arrears: 28%, against 10% of the usable reports that
  are not on alert. The page counts them under "Late sign". They are not alerts, because neither
  field says whether the delay is over 90 days.
- **The list is sorted by issues on alert, not by share.** One issuer has three alerts in
  three usable reports. That is 100%, but says little next to an issuer with hundreds of reports.
- **An issue counts for the issuer that filed that month's report.** After a transfer, earlier months
  stay with the previous issuer, so an issuer's share can change without any new delay.
- A high share describes the issues a company administers. It does not measure the company's own
  finances.
