-- Every special fund in the CIS reports' fund-by-fund table, each quarter from March 2025, with its share of all
-- special funds and its rank. The March 2026 report is not in the archive, so that quarter is missing.
with funds as (
    select quarter_end, file, manager, fund, currency, is_mansa_x, name_says_special, sum(aum_kes) as aum_kes
    from {{ ref('int_cis__special_funds') }}
    where not is_total_row
    group by 1, 2, 3, 4, 5, 6, 7
)

select
    quarter_end,
    file as source_file,
    manager,
    fund,
    currency,
    is_mansa_x,
    name_says_special,
    aum_kes / 1e9 as aum_bn,
    aum_kes / sum(aum_kes) over (partition by quarter_end) as share_of_special,
    rank() over (partition by quarter_end order by aum_kes desc) as rank_in_quarter,
    count(*) over (partition by quarter_end) as funds_in_quarter
from funds
