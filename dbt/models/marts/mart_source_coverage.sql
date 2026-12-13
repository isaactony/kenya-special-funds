-- Every document the project reads, with the latest period it covers and how many figures were taken from it.
select 'CIS report' as source, r.file, max(c.period_ended) as period_end, count(c.*) as figures
from {{ ref('stg_cis__reports') }} as r
left join {{ ref('stg_cis__cells') }} as c using (file)
group by 1, 2
union all
select 'CMA bulletin', d.file, max(v.quarter_end), count(v.*)
from {{ ref('stg_cma__documents') }} as d
left join {{ ref('int_bulletin__scheme_values') }} as v using (file)
group by 1, 2
union all
select 'SIB ' || replace(d.kind, '_', ' '), d.file, d.period_end,
       (select count(*) from {{ ref('stg_sib__factsheet_items') }} i where i.file = d.file)
       + (select count(*) from {{ ref('stg_sib__account_lines') }} a where a.file = d.file)
from {{ ref('stg_sib__documents') }} as d
union all
select 'CMA press release', file, max(published), count(*)
from {{ ref('stg_cma__press_paragraphs') }}
group by 1, 2
