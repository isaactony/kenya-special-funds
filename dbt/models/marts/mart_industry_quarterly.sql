-- The unit trust industry each quarter, with special funds and Standard Investment Bank's Mansa-X funds split out.
--
-- Special funds have their own line in the CIS reports from March 2020. Each figure is the one printed most often
-- across the reports that carry it, ties going to the latest report. Standard Investment Bank's assets come from the
-- bulletins' scheme table, where SIB first appears in September 2024. Before that the CMA's statistics did not count
-- Mansa-X at all, so "special funds excluding Mansa-X" is only like for like from that quarter on.
with votes as (
    select quarter_end, fund_type, value, count(*) as printings, max(report_period) as latest_report
    from {{ ref('int_cis__fund_type_observations') }}
    where fund_type in ('special', 'money_market')
    group by 1, 2, 3
),

picked as (
    select distinct on (quarter_end, fund_type) quarter_end, fund_type, value
    from votes
    order by quarter_end, fund_type, printings desc, latest_report desc
),

sib as (
    select quarter_end, aum_kes
    from {{ ref('int_bulletin__scheme_values') }}
    where scheme = 'Standard Investment Bank'
),

sib_picked as (
    select distinct on (quarter_end) quarter_end, aum_kes
    from sib
    order by quarter_end, aum_kes desc
)

select
    t.quarter_end,
    t.total_aum / 1e9 as total_aum_bn,
    m.value / 1e9 as money_market_bn,
    s.value / 1e9 as special_bn,
    s.value / t.total_aum as special_share,
    m.value / t.total_aum as money_market_share,
    nullif(x.aum_kes, 0) / 1e9 as mansa_x_bn,
    case when x.aum_kes > 0 then (s.value - x.aum_kes) / 1e9 end as special_excl_mansa_x_bn,
    case when x.aum_kes > 0 then x.aum_kes / s.value end as mansa_x_share_of_special,
    case when x.aum_kes > 0 then x.aum_kes / t.total_aum end as mansa_x_share_of_industry,
    (s.value - lag(s.value) over (order by t.quarter_end)) / 1e9 as special_change_bn,
    (t.total_aum - lag(t.total_aum) over (order by t.quarter_end)) / 1e9 as total_change_bn
from {{ ref('int_cis__industry_totals') }} as t
left join picked as s on s.quarter_end = t.quarter_end and s.fund_type = 'special'
left join picked as m on m.quarter_end = t.quarter_end and m.fund_type = 'money_market'
left join sib_picked as x on x.quarter_end = t.quarter_end
where t.quarter_end >= '2020-03-31'
