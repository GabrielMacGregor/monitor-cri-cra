-- CRI and CRA files name the amount paid in differently.
{% set columns %}
    Classe as class_name,
    Situacao = 'Em atraso' as is_late,
    {{ amount("columns('^(Valor_)?Total_Integralizado$')") }} as paid_in_amount
{% endset %}
{{ from_cvm('classes', columns, one_row_per_report=false) }}
