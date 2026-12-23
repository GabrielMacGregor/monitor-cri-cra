-- One row per CRI/CRA. The key includes the type because one code is used by both a CRI and a
-- CRA. A code reported by two issuers is one certificate that was
-- transferred: their months never overlap.
select
    certificate_key,
    security_type,
    certificate_code,
    arg_max(issue_name, reference_month) as issue_name,
    arg_max(issued_on, reference_month) as issued_on,
    arg_max(backing_type, reference_month) as backing_type,
    arg_max(issuer_cnpj, reference_month) as current_issuer_cnpj,
    arg_max(trustee_name, reference_month) as current_trustee_name,
    count(distinct issuer_cnpj) > 1 as was_transferred,
    min(reference_month) as first_month,
    max(reference_month) as last_month
from {{ ref('int_report_versions') }}
group by all
