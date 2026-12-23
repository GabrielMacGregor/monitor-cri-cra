-- Alerts this month = alerts last month + arrivals - departures.
with monthly as (
    select
        months.reference_month,
        count(*) filter (where movement in ('entered', 'stayed', 'returned', 'first_seen')) as on_alert,
        count(*) filter (where movement in ('entered', 'returned', 'first_seen')) as arrived,
        count(*) filter (where movement in ('left', 'still_unpaid', 'no_usable_report')) as departed
    from {{ ref('dim_month') }} as months
    left join {{ ref('fct_alert_movements') }} using (reference_month)
    group by all
),

compared as (
    select *, lag(on_alert, 1, 0) over (order by reference_month) as on_alert_before from monthly
)

select * from compared where on_alert <> on_alert_before + arrived - departed
