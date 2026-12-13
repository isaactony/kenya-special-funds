-- Each audited figure for each Mansa-X sub-fund and year, named by the account_line_map seed.
-- Every report prints two years, so most years are printed twice; both printings are kept here.
--
-- Assets are itemised on the face of the 2024 balance sheet but only in notes 8 and 9 in 2025, so for each report
-- and sub-fund the asset lines come from the balance sheet when it itemises them and from the notes otherwise.
with mapped as (
    select l.*, m.measure
    from {{ ref('stg_sib__account_lines') }} as l
    join {{ ref('account_line_map') }} as m
        on l.label ~* m.label_pattern
       and (m.kind = l.kind
            or (m.kind = 'asset' and l.kind in ('position', 'asset_note'))
            or (m.kind = 'holders_note' and l.kind = 'changes'))
),

-- the unit holder note is the fuller source, so the statement of changes only fills a line the note leaves out
ranked as (
    select *, case when kind = 'changes' then 2 else 1 end as kind_rank
    from mapped
),

best as (
    select * from ranked as r
    where kind_rank = (select min(kind_rank) from ranked as x
                       where x.file = r.file and x.fund = r.fund and x.measure = r.measure)
),

itemised as (
    select file, fund, bool_or(kind = 'position' and measure like 'asset\_%') as on_face
    from best
    group by 1, 2
),

chosen as (
    select m.*
    from best as m
    join itemised as i using (file, fund)
    where m.measure not like 'asset\_%'
       or (i.on_face and m.kind = 'position')
       or (not i.on_face and m.kind = 'asset_note')
)

select file, report_year, fund, measure, report_year as year, current_value as value, page, line, label_as_printed,
       'current' as column_printed
from chosen
where current_value is not null
union all
select file, report_year, fund, measure, report_year - 1 as year, prior_value as value, page, line, label_as_printed,
       'prior' as column_printed
from chosen
where prior_value is not null
