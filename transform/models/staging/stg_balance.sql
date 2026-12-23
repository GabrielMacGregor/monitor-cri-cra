-- CRI and CRA files name the receivables column differently.
{% set columns %}
    {{ amount('Ativo') }} as total_assets_amount,
    {{ amount("columns('^(Creditos|Direitos_Creditorios)$')") }} as balance_receivables_amount,
    {{ amount('Creditos_Vencidos') }} as balance_overdue_amount,
    {{ amount('Valor_Atualizado_Emissao') }} as issue_value
{% endset %}
{{ from_cvm('balance', columns) }}
