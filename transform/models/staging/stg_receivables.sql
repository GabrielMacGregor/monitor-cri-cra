-- Unpaid receivables are the project's delinquency signal. CRI reports only have them from
-- July 2022 on, when CVM changed the form. See docs/decisions.md.
{% set columns %}
    {{ amount('A_Vencer') }} as not_due_amount,
    {{ amount('Nao_Pagos') }} as unpaid_amount,
    {{ amount('Nao_Pagos_Ate30Dias') }} as unpaid_1_30,
    {{ amount('Nao_Pagos_31a60Dias') }} as unpaid_31_60,
    {{ amount('Nao_Pagos_61a90Dias') }} as unpaid_61_90,
    {{ amount('Nao_Pagos_91a120Dias') }} as unpaid_91_120,
    {{ amount('Nao_Pagos_121a150Dias') }} as unpaid_121_150,
    {{ amount('Nao_Pagos_151a180Dias') }} as unpaid_151_180,
    {{ amount('Nao_Pagos_181a360Dias') }} as unpaid_181_360,
    {{ amount('Nao_Pagos_Acima361Dias') }} as unpaid_over_360
{% endset %}
{{ from_cvm('receivables', columns) }}
