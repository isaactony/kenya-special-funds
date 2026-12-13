-- The top ten holdings and the regional split printed on each Mansa-X fact sheet. Regions are kept only for sheets
-- where all five regions were read and they add up to 100% within a point.
with geo as (
    select sheet_period, fund, count(*) as regions, sum(value) as total
    from {{ ref('stg_sib__factsheet_items') }}
    where item = 'geography'
    group by 1, 2
)

select
    i.sheet_period,
    i.fund,
    i.item,
    case when i.item = 'top_holding' then substr(i.label, 1, 2)::int end as holding_rank,
    case when i.item = 'top_holding' then substr(i.label, 4) else i.label end as name,
    i.value as weight_pct,
    i.file as source_file
from {{ ref('stg_sib__factsheet_items') }} as i
left join geo as g using (sheet_period, fund)
where i.item = 'top_holding'
   or (i.item = 'geography' and g.regions = 5 and abs(g.total - 100) <= 1)
