-- Special funds the CMA announced approving in its press releases, one row per fund as printed, with the release
-- date. "Classes" counts shilling and dollar versions of one fund separately where the release names both.
-- Karsis's release gives strategies, not fund names, so it has no count.
select
    p.published,
    a.manager,
    a.fund_as_printed,
    a.classes::int as classes,
    a.approval,
    p.title as release_title,
    a.release_file,
    sum(a.classes::int) over (order by p.published, a.fund_as_printed) as cumulative_classes
from {{ ref('special_fund_approvals') }} as a
join (select distinct file, published, title from {{ ref('stg_cma__press_paragraphs') }}) as p
  on p.file = a.release_file
