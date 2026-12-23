{% set columns %}
    trim(Companhia_Emissora) as issuer_name,
    trim(Agente_Fiduciario) as trustee_name,
    trim(Nome_Emissao) as issue_name,
    nullif(Data_Emissao::date, date '1899-12-31') as issued_on,
    Data_Entrega::date as submitted_on,
    Tipo_Lastro as backing_type
{% endset %}
{{ from_cvm('reports', columns) }}
