-- How concentrated special funds are each quarter: the number of funds, how many hold under a billion shillings,
-- the share of the largest fund, of the four Mansa-X funds and of the largest five managers, and the
-- Herfindahl-Hirschman index by manager (shares in percent, squared and summed, so 10,000 is one manager).
with by_manager as (
    select quarter_end, manager, sum(aum_bn) as aum_bn
    from {{ ref('mart_special_funds') }}
    group by 1, 2
),

managers as (
    select
        quarter_end,
        count(*) as managers,
        sum(power(100 * aum_bn / sum_bn, 2)) as hhi_by_manager,
        sum(aum_bn) filter (where manager_rank <= 5) / max(sum_bn) as top5_manager_share
    from (
        select *, sum(aum_bn) over (partition by quarter_end) as sum_bn,
               rank() over (partition by quarter_end order by aum_bn desc) as manager_rank
        from by_manager
    ) m
    group by 1
)

select
    f.quarter_end,
    count(*) as funds,
    count(*) filter (where f.aum_bn < 1) as funds_under_1bn,
    count(*) filter (where f.aum_bn < 0.1) as funds_under_100m,
    sum(f.aum_bn) as special_bn,
    max(f.share_of_special) as largest_fund_share,
    sum(f.share_of_special) filter (where f.is_mansa_x) as mansa_x_share,
    sum(f.aum_bn) filter (where not f.is_mansa_x) as others_bn,
    percentile_cont(0.5) within group (order by f.aum_bn) as median_fund_bn,
    m.managers,
    m.hhi_by_manager,
    m.top5_manager_share
from {{ ref('mart_special_funds') }} as f
join managers as m using (quarter_end)
group by f.quarter_end, m.managers, m.hhi_by_manager, m.top5_manager_share
