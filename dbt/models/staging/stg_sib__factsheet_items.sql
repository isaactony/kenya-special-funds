-- One figure from a Mansa-X fact sheet: a return, a holding, a region or a term of the fund.
-- Percentages become numbers in percent. Terms keep their text, with the amount pulled out where there is one.
select
    i.file,
    d.period_end as sheet_period,
    i.page::int as page,
    i.fund,
    i.item,
    nullif(i.label, '') as label,
    i.value_text,
    case
        when i.value_text ~ '^-?[0-9.]+%$' then rtrim(i.value_text, '%')::numeric
        when i.item in ('aum', 'minimum_investment', 'minimum_top_up', 'growth_of_1m', 'growth_of_10k')
            then replace(substring(i.value_text from '[0-9][0-9,.]*'), ',', '')::numeric
    end as value,
    nullif(i.x, '')::int as x,
    nullif(i.y, '')::int as y
from {{ source('raw', 'factsheet_items') }} as i
join {{ ref('stg_sib__documents') }} as d using (file)
