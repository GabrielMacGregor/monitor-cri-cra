{% set columns %}
    {{ amount('Creditos_Vencidos') }} as balance_overdue_amount,
    {{ amount('Valor_Atualizado_Emissao') }} as issue_value
{% endset %}
{{ from_cvm('balance', columns) }}
