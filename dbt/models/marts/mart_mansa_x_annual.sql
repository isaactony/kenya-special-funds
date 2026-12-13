-- Mansa-X's yearly returns as the fact sheets print them, against the same year's Treasury bill rate, inflation and
-- the shilling's move against the dollar.
--
-- The printed yearly return is the four quarterly returns added together, and gross is net plus the 5% charge.
-- Compounding the quarters, as the sheets' own "growth of KES 1 million" figure does, gives a higher yearly figure,
-- so both are here. The 2022 dollar figure covers the fund's first quarter only and the sheets mark it annualised.
with printed as (
    select fund, period_end, basis, return_pct, annualised, count(*) as printings,
           row_number() over (partition by fund, period_end, basis order by count(*) desc, max(sheet_period) desc) as pick
    from {{ ref('int_sib__returns') }}
    where period_kind = 'year'
    group by 1, 2, 3, 4, 5
),

years as (
    select
        fund,
        extract(year from period_end)::int as year,
        max(return_pct) filter (where basis = 'net') as net_return_pct,
        max(return_pct) filter (where basis = 'gross') as gross_return_pct,
        bool_or(annualised) as annualised
    from printed
    where pick = 1
    group by 1, 2
),

quarters as (
    select fund, extract(year from quarter_end)::int as year, count(*) as quarters,
           sum(net_return_pct) as summed_pct,
           100 * (exp(sum(ln(1 + net_return_pct / 100))) - 1) as compounded_pct
    from {{ ref('mart_mansa_x_returns') }}
    group by 1, 2
),

benchmarks as (
    select
        extract(year from month)::int as year,
        avg(tbill_91) as tbill_91_avg,
        -- the IMF's index joins the old and the February 2019 consumer price baskets, so its change over 2019 is not
        -- the published inflation rate. Inflation is used from 2020.
        max(inflation) filter (where extract(month from month) = 12 and month >= '2020-01-01') as inflation_dec
    from {{ ref('mart_rates_monthly') }}
    group by 1
),

fx as (
    select extract(year from month)::int as year,
           max(kes_per_usd_end) filter (where extract(month from month) = 12) as kes_per_usd_dec
    from {{ ref('stg_imf__usd_rate') }}
    group by 1
)

select
    y.fund,
    y.year,
    y.net_return_pct,
    y.gross_return_pct,
    y.gross_return_pct - y.net_return_pct as charge_points,
    y.annualised,
    q.quarters,
    q.summed_pct as quarters_summed_pct,
    case when q.quarters = 4 then q.compounded_pct end as quarters_compounded_pct,
    b.tbill_91_avg,
    b.inflation_dec,
    100 * ((1 + y.net_return_pct / 100) / (1 + b.inflation_dec / 100) - 1) as real_net_return_pct,
    100 * (fx.kes_per_usd_dec / prev.kes_per_usd_dec - 1) as kes_per_usd_change_pct,
    case when y.fund = 'USD'
         then 100 * ((1 + y.net_return_pct / 100) * fx.kes_per_usd_dec / prev.kes_per_usd_dec - 1) end as usd_fund_in_shillings_pct,
    y.net_return_pct - b.tbill_91_avg as net_over_tbill_points
from years as y
left join quarters as q using (fund, year)
left join benchmarks as b using (year)
left join fx using (year)
left join fx as prev on prev.year = y.year - 1
