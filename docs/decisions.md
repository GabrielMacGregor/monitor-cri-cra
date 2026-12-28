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

## Gold is rebuilt from scratch and published only if it passes

Each build starts from every stored copy, so nothing depends on the previous build and any published
table can be reproduced. Silver and the DuckDB file are not published, for the same reason.

- A failed dbt test stops the publication, and the previous tables stay in the `gold` release.
- So does a fall of more than 1% in the number of reports. Every version is kept, so the number only
  falls when the model changes or something went wrong. When the fall is intended, the workflow is
  run by hand with "Publish even if there are fewer reports than before".
- Pull requests that change the model build it with the real data too, but publish nothing.
- The files are replaced one at a time. A refresh during those seconds could mix two builds, which
  the next refresh corrects.

## Bad figures are marked, not fixed

- The unpaid ratio is empty when an amount is missing or negative, when there is no portfolio, or
  when the portfolio is implausible (next section). Showing 0% would read as "everything is paid".
  `no_ratio_reason` says which one it was, and the amounts stay as reported.
- One CRI report has bands that do not add up to its own total (`bands_match_total`).
- Reports without a usable certificate code are left out.
- The total value of an issue is only used to check the portfolio, together with other figures: one
  CRA was filed as BRL 340 billion.

## A portfolio nothing else supports is implausible

The ratios divide by the portfolio (unpaid plus not yet due). In 50 reports of 42 certificates it is
above BRL 10 billion, up to BRL 1,109 billion, while the largest believable one is BRL 3.9 billion.
Most are Opea certificates in August 2025, all at about BRL 435 billion, and two of them repeated
the figure until December. The ratio falls to about zero, so alerts ended and started again for no
reason.

The options were compared on every report with a ratio. "Supported" counts the marked reports in
which another figure (assets, receivables on the balance sheet, issue value, amount paid in or the
certificate's median portfolio) is at least half of the portfolio, so it is probably right. "False
exits" are the alerts that ended only because of a portfolio marked by the chosen rule.

| Marked when the portfolio is | Reports | Supported | On alert | False exits avoided |
|---|---|---|---|---|
| Above BRL 10 billion | 50 | 1 | 0 | 16 of 18 |
| Above 5x the certificate's median | 1,365 | 1,292 | 198 | 18 |
| Above 5x the balance sheet and issue value | 291 | 221 | 95 | 18 |
| Above 5x every other figure in the report | 82 | 14 | 1 | 18 |
| Above 3x all of those and the median | 82 | 0 | 1 | 18 |
| Above 5x all of those and the median | 66 | 0 | 0 | 18 |
| Above 10x all of those and the median | 60 | 0 | 0 | 17 |
| **Above BRL 10 billion, or 5x all of those and the median** | **68** | **1** | **0** | **18** |

- History alone fails because portfolios do change size, and some certificates were filed in the
  wrong unit for months, which makes the median the wrong figure.
- The report alone fails because the balance sheet is often left near zero, mostly in the last
  reports of an issue.
- The fixed limit alone misses 18 reports, such as BRL 6.2 billion for a certificate of BRL 120
  million, and BRL 204 million for one of BRL 4 million that was fully unpaid.
- The fixed limit is still needed for two reports whose other figures are also absurd:
  `CRA-BRLSECCRA083` in August 2026 (BRL 340 billion on the balance sheet) and `CRI-BRAPCSCRIEM7` in
  August 2022 (BRL 268 billion paid in, the one "supported" report).
- Five times falls in a gap: below the fixed limit, no report is between 4.6 and 6.7 times. Closer
  figures can come from a different way of valuing the same receivables.

What the rule misses: errors under five times (`CRI-16E0124944` in March 2025, 3.6 times, still
leaves and re-enters), and errors repeated in the balance sheet below BRL 10 billion
(`CRI-BRAPCSCRIHS7` in April 2025). The median uses all known months, so a new report can change the
mark of an old one.

An alert goes on through a marked month. `fct_alert_movements` shows `no_usable_report` and, if the
next usable report is still over the limit, `returned`. The limits are `largest_portfolio` and
`portfolio_tolerance` in `transform/dbt_project.yml`.

## An alert is more than 10% of the portfolio unpaid for over 90 days

Four rules were compared by what happened six months after an issue crossed each limit, for
crossings between the start of each series and April 2026:

| Rule | Crossings | More than 5% unpaid | 5% or less unpaid | No usable report |
|---|---|---|---|---|
| Any delay, above 5% | 730 | 51% | 34% | 15% |
| Any delay, above 10% | 654 | 54% | 31% | 16% |
| Over 90 days, above 5% | 537 | 63% | 24% | 13% |
| **Over 90 days, above 10%** | **463** | **67%** | **19%** | **15%** |

The chosen rule is the one most often followed by lasting delays. The cost is a later warning. The
limit is the `alert_limit` variable in `transform/dbt_project.yml`.

How to read `fct_alerts`:

- Only `below_limit` means the share over 90 days went back down. An issue that stops reporting or is
  left without a portfolio has its own status, because neither shows that the debt was paid.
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
the next: 206 on alert in September, plus 15 that entered and 8 that returned, minus 10 back under
the limit, 2 still unpaid and 15 without a usable report, gives 202 in October. A dbt test checks
this for every month.

**Leaving the list does not always mean the debt was paid.** One CRA had BRL 481 million, all of its
portfolio, more than 360 days late in July 2025. In August it reported BRL 502 million, still all of
it, as less than 90 days late. `still_unpaid` separates the exits in which more than 10% of the
portfolio is unpaid when any delay is counted: 69 of the 384 up to October 2026. Of those up to
October 2025, 80% were on alert again within 12 months, against 43% of the other exits. The alert
rule and the number on alert stay the same.

`left` only looks at the receivables table. In 56 of those 315 exits, seven of them in October 2026,
the same report has a class in arrears, or overdue receivables on the balance sheet above 10% of the
portfolio. They have no label of their own, because they came back almost as often as the rest: 48%
against 42% within 12 months.

Issuers spell their own name in several ways, so the page uses the most common spelling of the last
12 months. Three typos of "Securitizadora" and one of "S.A." are corrected in `dim_issuer`.

In the list of issues on alert, "≤ 2022-07" means that the first usable report was already over the
limit, so the alert may have started earlier. In October 2026 that is the case for 24 of the 202
alerts, and 19 of those start in July 2022, the first month of the CRI series.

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

## GitHub Actions runs production and Airflow runs locally

Production is a weekly job with a few steps, and GitHub Actions does it for free, with no server to
keep on, next to the Releases and the website it publishes to. Airflow would need a machine that is
always on. It is here to practice orchestration with the real pipeline: runs with a history, retries
per task, parameters and a view of where a run stopped. It would become the better choice for
production with many pipelines that depend on each other, or runs that must restart from the middle.

- **GitHub does not guarantee scheduled runs.** They can start hours late or be skipped, and CVM
  usually replaces the files on Sundays, so a missed week can lose a version for good. The collection
  is scheduled for Monday and again for Wednesday. When nothing changed, the second run only adds
  lines to the manifest and rebuilds the same tables.
- **Airflow has no logic of its own.** Each task calls the command that GitHub Actions also calls, so
  there is one implementation. Starting from the same 16 stored copies, on 28 December 2026, the five
  exported tables were identical to the published ones, row by row (144,609 reports).
- **It cannot change production.** It has no token, and its data is in a Docker volume, because the
  default folder contains `data/manifest.jsonl`, which only GitHub Actions should write. A volume
  also avoids keeping the DuckDB file in a folder shared with Windows.
- **One container, with SQLite for Airflow's own records.** `airflow standalone` starts every
  component together and used about 1 GB of memory. Airflow recommends this only for development. For
  a team it would be PostgreSQL and separate components; the official Compose file, with Celery and
  Redis, asks for at least 4 GB.
- **dbt has its own environment inside the image.** dbt-core 1.12.8 needs `pathspec` below 1.1 and
  the tested set of Airflow 3.4.1 has 1.1.1. Tasks call that environment by its path.
- **Only one run at a time, and no backfill.** DuckDB accepts one process writing. A pool with one
  slot is not enough: in a test, a backfill of three dates ran three loads and then three dbt builds,
  because a backfill does not follow the DAG's `max_active_runs`. The DAG refuses backfills.
- **Past years are a parameter, not dates.** A backfill repeats a run for each past date, which is
  useful when the source can answer for that date. CVM only has today's version of each yearly file,
  so every date would download the same thing. `all_years` asks for the older files once.
- **A second run does not duplicate data.** The collection stores a file only if its content changed,
  and the load and dbt rebuild their tables from all the copies.
- **Only the collection is tried again.** A network problem can pass. A failed data test gives the
  same result every time, and repeating it only delays the warning.
- **The reference changes only after the check passes.** The export goes to a separate folder, and
  the check copies it over the last approved tables. A rejected run leaves them as they were.
- **A failure appears in the interface and in the task's log.** E-mail or chat would need a password
  on each computer, for runs that one person starts and watches.
