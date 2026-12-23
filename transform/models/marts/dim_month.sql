-- Issuers have about two months to file, so the newest month is always partial. A month counts
-- as complete when it has at least 90% of the reports of the month before.
with months as (
    select reference_month, count(*) as reports
    from {{ ref('fct_delinquency') }}
    group by all
),

compared as (
    select *, reports >= 0.9 * lag(reports, 1, 0) over (order by reference_month) as is_complete
    from months
)

select
    *,
    reference_month = max(reference_month) filter (where is_complete) over () as is_latest_complete
from compared
