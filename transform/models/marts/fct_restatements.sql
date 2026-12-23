-- One row per correction seen since collection started: what a report said and says now.
with versions as (
    select
        *,
        lag(version) over report as previous_version,
        lag(unpaid_amount) over report as previous_unpaid_amount,
        lag(not_due_amount) over report as previous_not_due_amount,
        lag(submitted_on) over report as previous_submitted_on
    from {{ ref('int_report_versions') }}
    window report as (
        partition by certificate_key, reference_month order by revision
    )
)

select
    certificate_key,
    reference_month,
    revision,
    issuer_cnpj,
    previous_version,
    version,
    previous_submitted_on,
    submitted_on,
    first_seen_at,
    previous_unpaid_amount,
    unpaid_amount,
    unpaid_amount - previous_unpaid_amount as unpaid_change,
    not_due_amount - previous_not_due_amount as not_due_change
from versions
where revision > 1
