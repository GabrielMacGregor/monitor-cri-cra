-- The transfer rule in dim_certificate only holds while this returns nothing.
select security_type, certificate_code, reference_month, collected_at
from {{ ref('stg_reports') }}
where length(certificate_code) > 1
group by all
having count(distinct issuer_cnpj) > 1
