-- Every row of the special funds table in the CIS reports (March 2025 onwards), named by special_fund_patterns.
-- The table's closing total is kept apart, under whichever label the report gave it that quarter.
with rows as (
    select
        file,
        period_ended as quarter_end,
        page,
        line,
        row_label,
        value as aum_kes,
        row_label ~* '^total' as is_total_row
    from {{ ref('stg_cis__cells') }}
    where fund_section = 'special' and amount_count = 1 and not row_is_quarter
)

select
    r.file,
    r.quarter_end,
    r.page,
    r.line,
    r.row_label,
    r.is_total_row,
    p.manager,
    p.fund,
    p.currency,
    p.fund ~* 'special' as name_says_special,
    p.fund like 'Mansa-X%' as is_mansa_x,
    count(p.fund) over (partition by r.file, r.line) as patterns_matched,
    r.aum_kes
from rows as r
left join {{ ref('special_fund_patterns') }} as p
    on not r.is_total_row and r.row_label ~* p.pattern
