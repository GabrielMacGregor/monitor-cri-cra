-- One row per certificate and month, with the latest known version of the report.
with latest as (
    select *
    from {{ ref('int_report_versions') }}
    where unpaid_amount is not null
    qualify row_number() over (
        partition by certificate_key, reference_month
        order by revision desc
    ) = 1
),

-- The portfolio is what the ratios divide by.
portfolios as (
    select
        *,
        case
            when unpaid_amount is null or not_due_amount is null then 'missing_amount'
            when unpaid_amount < 0 or not_due_amount < 0 then 'negative_amount'
            when unpaid_amount + not_due_amount = 0 then 'no_portfolio'
        end as input_problem,
        case when input_problem is null then unpaid_amount + not_due_amount end as portfolio
    from latest
),

-- A portfolio is implausible when it is larger than any issue, or when nothing else comes close
-- to it: neither the rest of the report nor the certificate's usual portfolio.
checked as (
    select
        *,
        coalesce(
            input_problem,
            case
                when portfolio > {{ var('largest_portfolio') }}
                    or portfolio > {{ var('portfolio_tolerance') }} * greatest(
                        total_assets_amount,
                        balance_receivables_amount,
                        issue_value,
                        paid_in_amount,
                        median(portfolio) over (partition by certificate_key)
                    )
                    then 'implausible_portfolio'
            end
        ) as no_ratio_reason
    from portfolios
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
    -- Left empty when the figures cannot be trusted: that does not mean "0% late".
    no_ratio_reason,
    case when no_ratio_reason is null then (unpaid_amount / portfolio)::double end as unpaid_ratio,
    case
        when no_ratio_reason is null
            then ((unpaid_91_180 + unpaid_181_360 + unpaid_over_360) / portfolio)::double
    end as unpaid_over_90_ratio,
    unpaid_over_90_ratio > {{ var('alert_limit') }}::double as is_on_alert,
    balance_overdue_amount,
    abs(unpaid_amount - balance_overdue_amount) > greatest(0.01 * unpaid_amount, 1)
        as disagrees_with_balance,
    has_late_class
from checked
