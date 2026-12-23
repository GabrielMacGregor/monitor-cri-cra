select certificate_key, reference_month
from {{ ref('fct_delinquency') }}
group by all
having count(*) > 1
