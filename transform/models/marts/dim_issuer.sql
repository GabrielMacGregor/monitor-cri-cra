select
    issuer_cnpj,
    arg_max(issuer_name, reference_month) as issuer_name,
    min(reference_month) as first_month,
    max(reference_month) as last_month
from {{ ref('int_report_versions') }}
group by all
