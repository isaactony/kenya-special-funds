-- Mansa-X's size from every source that prints it: the fact sheets, the audited accounts, the CMA's bulletins
-- (Standard Investment Bank's line in the scheme table) and the CIS reports' fund-by-fund table. KES funds and the
-- dollar funds converted at the month-end rate are shown separately.
with sheets as (
    select sheet_period as as_of, 'fact sheet' as source, fund,
           value * case when fund = 'KES' then 1e9 else 1e6 end as amount
    from {{ ref('stg_sib__factsheet_items') }}
    where item = 'aum'
),

accounts as (
    select make_date(year, 12, 31), 'audited accounts', upper(fund), value
    from {{ ref('mart_mansa_x_accounts') }}
    where measure = 'unit_holder_balances' and fund in ('kes', 'usd')
),

cis as (
    select quarter_end, 'CIS report', currency, aum_bn * 1e9
    from {{ ref('mart_special_funds') }}
    where fund in ('Mansa-X Special Fund KES', 'Mansa-X Special Fund USD')
),

bulletin as (
    select quarter_end, 'CMA bulletin (all SIB funds)', 'all', mansa_x_bn * 1e9
    from {{ ref('mart_industry_quarterly') }}
    where mansa_x_bn is not null
),

unioned as (
    select * from sheets union all select * from accounts union all select * from cis union all select * from bulletin
)

select
    u.as_of,
    u.source,
    u.fund,
    u.amount,
    case when u.fund = 'USD' and u.source in ('fact sheet', 'audited accounts')
         then u.amount * r.kes_per_usd_end else u.amount end / 1e9 as kes_bn
from unioned as u
left join {{ ref('stg_imf__usd_rate') }} as r on r.month = date_trunc('month', u.as_of)::date
