-- The audited accounts of each Mansa-X sub-fund, one row per year and figure, in shillings for the KES funds and
-- dollars for the USD funds. Each year comes from that year's own report. 2023 has no report of its own on SIB's
-- site, so it comes from the 2024 report's comparative column. mart_checks compares every comparative with the
-- original where both exist.
select distinct on (v.fund, v.year, v.measure)
    v.fund,
    case when v.fund like '%usd' then 'USD' else 'KES' end as currency,
    v.year,
    v.measure,
    m.description,
    v.value,
    v.column_printed,
    v.file as source_file,
    v.page
from {{ ref('int_sib__account_values') }} as v
left join {{ ref('account_line_map') }} as m using (measure)
order by v.fund, v.year, v.measure, v.column_printed = 'current' desc, v.report_year
