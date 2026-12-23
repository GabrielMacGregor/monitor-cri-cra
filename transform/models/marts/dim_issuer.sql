-- Issuers spell their own name in different ways, sometimes with typos. The name shown is the
-- most common spelling in the issuer's last 12 months, with ties settled alphabetically.
-- Three typos of "Securitizadora" are fixed by hand: large issuers misspell it in most reports.
-- So is "S.A4", which one issuer files in most of its own. Names without letters, such as "0", are
-- only used when there is no other.
with spellings as (
    select
        issuer_cnpj,
        regexp_replace(
            regexp_replace(
                issuer_name, 'Securtizadora|Securitizdora|SECURIZADORA', 'Securitizadora'
            ),
            'S\.A4$', 'S.A.'
        ) as issuer_name,
        reference_month,
        max(reference_month) over (partition by issuer_cnpj) as last_month
    from {{ ref('int_report_versions') }}
),

names as (
    select issuer_cnpj, issuer_name
    from spellings
    where reference_month > last_month - interval 12 month
    group by issuer_cnpj, issuer_name
    qualify row_number() over (
        partition by issuer_cnpj
        order by regexp_matches(issuer_name, '[A-Za-z]') desc, count(*) desc, issuer_name
    ) = 1
)

select
    issuer_cnpj,
    names.issuer_name,
    min(reference_month) as first_month,
    max(reference_month) as last_month
from spellings
inner join names using (issuer_cnpj)
group by all
