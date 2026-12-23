-- The unpaid ratio is empty if, and only if, the report says why. The share over 90 days can also
-- be empty on its own, when the issuer left the bands blank.
select * from {{ ref('fct_delinquency') }}
where (unpaid_ratio is null) <> (no_ratio_reason is not null)
    or (unpaid_over_90_ratio is not null and no_ratio_reason is not null)
