-- One CRI report (September 2022) was filed with bands that do not add up. A handful is an
-- issuer's mistake, and more than that suggests we are reading the file wrong.
{{ config(warn_if='>1', error_if='>5') }}
select * from {{ ref('fct_delinquency') }} where not bands_match_total
