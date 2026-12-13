-- Mansa-X's quarterly net returns from the fact sheets, next to what a 91-day Treasury bill paid over the same
-- quarter, what prices did, and how far the shilling moved against the dollar.
--
-- A quarter's return is printed on up to five sheets. The figure used is the one printed most often, ties going to
-- the latest sheet. The bill's quarterly return is the quarter's average annual rate divided by four, and inflation
-- is the change in the consumer price index from the last month of the previous quarter to the last month of this one.
with votes as (
    select fund, period_end, return_pct, count(*) as printings, max(sheet_period) as latest_sheet
    from {{ ref('int_sib__returns') }}
    where period_kind = 'quarter'
    group by 1, 2, 3
),

quarters as (
    select distinct on (fund, period_end) fund, period_end, return_pct, printings
    from votes
    order by fund, period_end, printings desc, latest_sheet desc
),

rates as (
    select date_trunc('quarter', month)::date as quarter_start, avg(tbill_91) as tbill_91_avg
    from {{ ref('mart_rates_monthly') }}
    group by 1
),

months as (
    select c.month, c.cpi, u.kes_per_usd_end
    from {{ ref('int_cpi_monthly') }} as c
    left join {{ ref('stg_imf__usd_rate') }} as u using (month)
)

select
    q.fund,
    q.period_end as quarter_end,
    'Q' || extract(quarter from q.period_end) || ' ' || extract(year from q.period_end) as quarter_label,
    q.return_pct as net_return_pct,
    q.printings,
    q.return_pct + 1.25 as return_before_charge_pct,
    r.tbill_91_avg / 4 as tbill_91_quarter_pct,
    100 * (now_m.cpi / prev_m.cpi - 1) as inflation_quarter_pct,
    100 * (now_m.kes_per_usd_end / prev_m.kes_per_usd_end - 1) as kes_per_usd_change_pct,
    q.return_pct - r.tbill_91_avg / 4 as excess_over_tbill_pct
from quarters as q
left join rates as r on r.quarter_start = date_trunc('quarter', q.period_end)::date
left join months as now_m on now_m.month = date_trunc('month', q.period_end)::date
left join months as prev_m on prev_m.month = (date_trunc('month', q.period_end) - interval '3 months')::date
