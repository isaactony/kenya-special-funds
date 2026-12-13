-- Every return printed on a Mansa-X fact sheet, one row per printing. A quarter's return appears on up to five
-- sheets and a year's on up to seven, so the same figure is usually printed several times.
select
    file,
    sheet_period,
    fund,
    case item
        when 'quarterly_net_return' then 'quarter'
        else 'year'
    end as period_kind,
    case item when 'annual_gross_return' then 'gross' else 'net' end as basis,
    label as period_label,
    case
        when item = 'quarterly_net_return' then
            (make_date(split_part(label, ' ', 2)::int, substr(label, 2, 1)::int * 3, 1)
             + interval '1 month' - interval '1 day')::date
        else make_date(substr(label, 1, 4)::int, 12, 31)
    end as period_end,
    label like '%annualised%' as annualised,
    value as return_pct,
    page, x, y
from {{ ref('stg_sib__factsheet_items') }}
where item in ('quarterly_net_return', 'annual_net_return', 'annual_gross_return')
