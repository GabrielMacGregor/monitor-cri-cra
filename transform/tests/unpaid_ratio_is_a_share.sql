select * from {{ ref('fct_delinquency') }} where unpaid_ratio not between 0 and 1
