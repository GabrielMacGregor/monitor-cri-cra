select certificate_key, started_month
from {{ ref('fct_alerts') }}
group by all
having count(*) > 1
