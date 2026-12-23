-- What happened to each alert in each month, compared with the calendar month before:
--   entered           crossed the limit
--   stayed            still over it
--   returned          over it again after a month without a usable report, same alert
--   first_seen        over it in the first usable report, so the real start is unknown
--   left              back at or under the limit, whatever the delay counted
--   still_unpaid      at or under it for debts over 90 days, but over it when any delay is counted
--   no_usable_report  was on alert, and this month has no report or no ratio in it
-- alert_started_month is the first report over the limit in the same alert.
with reports as (
    select
        certificate_key,
        reference_month,
        is_on_alert,
        unpaid_91_180 + unpaid_181_360 + unpaid_over_360 as unpaid_over_90,
        unpaid_over_90_ratio,
        unpaid_ratio
    from {{ ref('fct_delinquency') }}
),

on_alert as (
    select * from reports where is_on_alert
),

present as (
    select
        now.certificate_key,
        now.reference_month,
        case
            when before.certificate_key is not null then 'stayed'
            when alerts.started_month < now.reference_month then 'returned'
            when alerts.start_is_known then 'entered'
            else 'first_seen'
        end as movement,
        alerts.started_month as alert_started_month,
        alerts.start_is_known,
        now.unpaid_over_90,
        now.unpaid_over_90_ratio
    from on_alert as now
    inner join {{ ref('fct_alerts') }} as alerts
        on alerts.certificate_key = now.certificate_key
        and now.reference_month between alerts.started_month and alerts.last_alert_month
    left join on_alert as before
        on before.certificate_key = now.certificate_key
        and before.reference_month = now.reference_month - interval 1 month
),

gone as (
    select
        before.certificate_key,
        months.reference_month,
        case
            when now.is_on_alert is null then 'no_usable_report'
            when now.unpaid_ratio > {{ var('alert_limit') }}::double then 'still_unpaid'
            else 'left'
        end as movement,
        alerts.started_month as alert_started_month,
        alerts.start_is_known,
        -- Last known figures, from the month before.
        before.unpaid_over_90,
        before.unpaid_over_90_ratio
    from on_alert as before
    inner join {{ ref('dim_month') }} as months
        on months.reference_month = before.reference_month + interval 1 month
    inner join {{ ref('fct_alerts') }} as alerts
        on alerts.certificate_key = before.certificate_key
        and before.reference_month between alerts.started_month and alerts.last_alert_month
    left join reports as now
        on now.certificate_key = before.certificate_key
        and now.reference_month = months.reference_month
    where now.is_on_alert is distinct from true
)

select
    moves.certificate_key,
    moves.reference_month,
    issuers.issuer_cnpj,
    moves.movement,
    moves.alert_started_month,
    moves.start_is_known,
    moves.unpaid_over_90,
    moves.unpaid_over_90_ratio
from (select * from present union all select * from gone) as moves
-- The issuer at that moment: for alerts that are gone, the one that filed the last report.
inner join {{ ref('fct_delinquency') }} as issuers
    on issuers.certificate_key = moves.certificate_key
    and issuers.reference_month = case
        when moves.movement in ('left', 'still_unpaid', 'no_usable_report')
            then moves.reference_month - interval 1 month
        else moves.reference_month
    end
