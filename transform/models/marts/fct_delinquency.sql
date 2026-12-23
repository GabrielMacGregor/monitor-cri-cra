-- One row per certificate and month, with the latest known version of the report.
with latest as (
    select *
    from {{ ref('int_report_versions') }}
    where unpaid_amount is not null
    qualify row_number() over (
        partition by certificate_key, reference_month
        order by revision desc
    ) = 1
)

select
    certificate_key,
    reference_month,
    issuer_cnpj,
    version,
    submitted_on,
    first_seen_at,
    not_due_amount,
    unpaid_amount,
    unpaid_1_30 + unpaid_31_60 + unpaid_61_90 as unpaid_1_90,
    unpaid_91_120 + unpaid_121_150 + unpaid_151_180 as unpaid_91_180,
    unpaid_181_360,
    unpaid_over_360,
    abs(unpaid_1_90 + unpaid_91_180 + unpaid_181_360 + unpaid_over_360 - unpaid_amount) <= 1
        as bands_match_total,
    -- Left empty when the inputs are negative or there is no portfolio: neither means "0% late".
    case
        when unpaid_amount >= 0 and not_due_amount >= 0 and unpaid_amount + not_due_amount > 0
            then (unpaid_amount / (unpaid_amount + not_due_amount))::double
    end as unpaid_ratio,
    case
        when unpaid_ratio is not null
            then ((unpaid_91_180 + unpaid_181_360 + unpaid_over_360)
                / (unpaid_amount + not_due_amount))::double
    end as unpaid_over_90_ratio,
    unpaid_over_90_ratio > {{ var('alert_limit') }}::double as is_on_alert,
    balance_overdue_amount,
    abs(unpaid_amount - balance_overdue_amount) > greatest(0.01 * unpaid_amount, 1)
        as disagrees_with_balance,
    has_late_class
from latest
