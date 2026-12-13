-- Shillings per US dollar, one row per month: the month's average and its last day.
select
    to_date(replace(period, '-M', '-') || '-01', 'YYYY-MM-DD') as month,
    max(value::numeric) filter (where indicator = 'XDC_USD.PA_RT') as kes_per_usd_average,
    max(value::numeric) filter (where indicator = 'XDC_USD.EOP_RT') as kes_per_usd_end
from {{ source('raw', 'imf_usd_rate') }}
group by 1
