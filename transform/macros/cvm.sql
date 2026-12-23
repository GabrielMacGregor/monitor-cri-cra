{# One row per report version in each collected copy, for CRI and CRA together. A few reports
   appear twice in the same file: the last line wins, in every table. #}
{% macro from_cvm(table, columns, one_row_per_report=true) %}
{% for dataset in ['cri', 'cra'] %}
select
    '{{ dataset | upper }}' as security_type,
    CNPJ_Emissora as issuer_cnpj,
    nullif(trim(Codigo_Identificacao_Certificado), '') as certificate_code,
    Data_Referencia::date as reference_month,
    Versao::int as version,
    _collected_at as collected_at,
    {{ columns }}
from {{ source('bronze', dataset ~ '_' ~ table) }}
{% if one_row_per_report %}
qualify row_number() over (
    partition by issuer_cnpj, certificate_code, reference_month, version, collected_at
    order by _row desc
) = 1
{% endif %}
{% if not loop.last %}union all{% endif %}
{% endfor %}
{% endmacro %}

{% macro amount(column) %}{{ column }}::decimal(28, 2){% endmacro %}

{% macro report_key() %}security_type, issuer_cnpj, certificate_code, reference_month, version, collected_at{% endmacro %}

{# Schemas are named exactly as configured, without the target prefix. #}
{% macro generate_schema_name(custom_schema_name, node) %}{{ custom_schema_name or target.schema }}{% endmacro %}
