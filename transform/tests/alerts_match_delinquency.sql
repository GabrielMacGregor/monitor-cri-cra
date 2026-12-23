-- Every month on alert belongs to exactly one alert.
with counts as (
    select
        (select count(*) from {{ ref('fct_delinquency') }} where is_on_alert) as months,
        (select sum(months_on_alert) from {{ ref('fct_alerts') }}) as in_alerts
)

select * from counts where months is distinct from in_alerts
