select certificate_key, reference_month
from {{ ref('fct_alert_movements') }}
group by all
having count(*) > 1
