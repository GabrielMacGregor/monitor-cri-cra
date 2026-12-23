-- One row per revision of a report. The same report shows up in every later copy of the file,
-- so a row is kept only when its content differs from the previous copy. That also catches
-- figures changed without a new version number, and figures changed back.
{% set tracked = [
    'version', 'submitted_on', 'unpaid_amount', 'not_due_amount', 'balance_overdue_amount',
    'issue_value', 'total_assets_amount', 'balance_receivables_amount', 'paid_in_amount',
    'unpaid_1_30', 'unpaid_31_60', 'unpaid_61_90', 'unpaid_91_120', 'unpaid_121_150',
    'unpaid_151_180', 'unpaid_181_360', 'unpaid_over_360'
] %}

with class_totals as (
    select
        {{ report_key() }},
        bool_or(is_late) as has_late_class,
        sum(paid_in_amount) as paid_in_amount
    from {{ ref('stg_classes') }}
    group by all
),

joined as (
    select
        *,
        security_type || '-' || certificate_code as certificate_key,
        md5(concat_ws('|' {% for c in tracked %}, coalesce({{ c }}::varchar, ''){% endfor %})) as content_hash
    from {{ ref('stg_reports') }}
    left join {{ ref('stg_receivables') }} using ({{ report_key() }})
    left join {{ ref('stg_balance') }} using ({{ report_key() }})
    left join class_totals using ({{ report_key() }})
    where length(certificate_code) > 1 -- a few reports have no usable code
    qualify row_number() over (
        partition by certificate_key, reference_month, collected_at order by version desc
    ) = 1
),

changes as (
    select *
    from joined
    qualify content_hash is distinct from lag(content_hash) over (
        partition by certificate_key, reference_month order by collected_at
    )
)

select
    * exclude (collected_at),
    collected_at as first_seen_at,
    row_number() over (
        partition by certificate_key, reference_month order by collected_at
    ) as revision
from changes
