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
