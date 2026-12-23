-- One row per alert: a run of reports with more than `alert_limit` of the portfolio unpaid for
-- over 90 days. Months without a ratio neither start nor end an alert.
{% set months_to_file = 3 %}

with readings as (
    select
        certificate_key,
        reference_month,
        unpaid_over_90_ratio,
        is_on_alert,
        lag(is_on_alert) over certificate as was_on_alert,
        lead(reference_month) over certificate as next_month
    from {{ ref('fct_delinquency') }}
    where is_on_alert is not null
    window certificate as (partition by certificate_key order by reference_month)
),

numbered as (
    select
        *,
        count(*) filter (where was_on_alert is distinct from true) over (
            partition by certificate_key order by reference_month
        ) as alert_number
    from readings
    where is_on_alert
),

alerts as (
    select
        certificate_key,
        alert_number,
        min(reference_month) as started_month,
        max(reference_month) as last_alert_month,
        -- The report right after the last one on alert is, by definition, back under the limit.
        arg_max(coalesce(next_month, date '9999-12-31'), reference_month) as next_month,
        count(*) as months_on_alert,
        max(unpaid_over_90_ratio) as peak_ratio,
        arg_max(unpaid_over_90_ratio, reference_month) as last_ratio,
        -- False when the certificate's first usable report was already over the limit.
        bool_or(was_on_alert is not null and not was_on_alert) as start_is_known
    from numbered
    group by all
),

last_reports as (
    select
        certificate_key,
        max(reference_month) as last_report_month,
        max(max(reference_month)) over () as latest_month
    from {{ ref('fct_delinquency') }}
    group by all
)

select
    certificate_key,
    alert_number,
    started_month,
    start_is_known,
    last_alert_month,
    nullif(next_month, date '9999-12-31') as ended_month,
    months_on_alert,
    months_on_alert > 1 as is_confirmed,
    peak_ratio,
    last_ratio,
    case
        when next_month < date '9999-12-31' then 'below_limit'
        when date_diff('month', last_report_month, latest_month) > {{ months_to_file }}
            then 'stopped_reporting'
        when last_report_month > last_alert_month then 'ratio_unavailable'
        else 'open'
    end as status
from alerts
inner join last_reports using (certificate_key)
