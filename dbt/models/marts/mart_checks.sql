-- Every consistency check run against the documents, one row per check and place. A check passes, or fails with an
-- explanation recorded in the known_source_issues seed after reading the PDF. Anything else fails the build.
with fund_table as (
    select file, quarter_end,
           sum(aum_kes) filter (where not is_total_row) as actual,
           max(aum_kes) filter (where is_total_row) as expected,
           max(row_label) filter (where is_total_row) as total_label
    from {{ ref('int_cis__special_funds') }}
    group by 1, 2
),

fund_type_line as (
    select file, quarter_end, max(value) as value
    from {{ ref('int_cis__fund_type_observations') }}
    where fund_type = 'special'
    group by 1, 2
),

fund_type_sums as (
    select file, quarter_end, table_block,
           sum(value) filter (where fund_type <> 'total') as actual,
           max(value) filter (where fund_type = 'total') as expected
    from {{ ref('int_cis__fund_type_observations') }}
    where table_shape = 'wide'
    group by 1, 2, 3
),

mansa_cis as (
    select quarter_end, sum(aum_bn) as cis_bn
    from {{ ref('mart_special_funds') }}
    where is_mansa_x
    group by 1
),

quarter_printings as (
    select fund, period_end, period_label, count(distinct return_pct) as values_printed,
           min(return_pct) as low, max(return_pct) as high,
           string_agg(distinct file, ', ') filter (where true) as files
    from {{ ref('int_sib__returns') }}
    where period_kind = 'quarter'
    group by 1, 2, 3
),

odd_printing as (
    -- the sheet whose figure disagrees with the most printed one
    select r.file, r.fund, r.period_end, r.return_pct, q.net_return_pct
    from {{ ref('int_sib__returns') }} as r
    join {{ ref('mart_mansa_x_returns') }} as q on q.fund = r.fund and q.quarter_end = r.period_end
    where r.period_kind = 'quarter' and r.return_pct <> q.net_return_pct
),

growth as (
    select fund, sheet_period, file, value,
           lag(value) over (partition by fund order by sheet_period) as before,
           lag(sheet_period) over (partition by fund order by sheet_period) as before_period
    from {{ ref('stg_sib__factsheet_items') }}
    where item in ('growth_of_1m', 'growth_of_10k')
),

growth_steps as (
    select g.fund, g.file, g.sheet_period, g.value / g.before as printed_ratio,
           (select exp(sum(ln(1 + r.net_return_pct / 100))) from {{ ref('mart_mansa_x_returns') }} as r
             where r.fund = g.fund and r.quarter_end > g.before_period and r.quarter_end <= g.sheet_period) as compounded
    from growth as g
    where g.before is not null
),

acc as (
    select fund, year, source_file,
           max(value) filter (where measure = 'opening_balance') as opening,
           max(value) filter (where measure = 'additions') as additions,
           max(value) filter (where measure = 'redemptions') as redemptions,
           max(value) filter (where measure = 'surplus') as surplus,
           coalesce(max(value) filter (where measure = 'withholding_tax'), 0) as wht,
           max(value) filter (where measure = 'closing_balance') as closing,
           max(value) filter (where measure = 'unit_holder_balances') as balances,
           max(value) filter (where measure = 'total_income') as income,
           coalesce(max(value) filter (where measure = 'total_expenses'),
                    max(value) filter (where measure = 'management_charge')
                    + coalesce(max(value) filter (where measure = 'purification_expense'), 0)) as expenses,
           max(value) filter (where measure = 'net_surplus') as net_surplus,
           max(value) filter (where measure = 'total_assets') as total_assets,
           sum(value) filter (where measure like 'asset\_%') as asset_lines
    from {{ ref('mart_mansa_x_accounts') }}
    group by 1, 2, 3
),

comparatives as (
    select c.fund, c.measure, c.year, p.file, c.value as expected, p.value as actual
    from {{ ref('mart_mansa_x_accounts') }} as c
    join {{ ref('int_sib__account_values') }} as p
      on p.fund = c.fund and p.measure = c.measure and p.year = c.year and p.column_printed = 'prior'
    where c.column_printed = 'current'
),

sheet_vs_accounts as (
    select s.fund, s.as_of, s.amount as expected, a.amount as actual
    from {{ ref('mart_mansa_x_size') }} as s
    join {{ ref('mart_mansa_x_size') }} as a on a.fund = s.fund and a.as_of = s.as_of and a.source = 'audited accounts'
    where s.source = 'fact sheet'
),

approvals as (
    select a.release_file, a.fund_as_printed,
           exists (select 1 from {{ ref('stg_cma__press_paragraphs') }} as p
                   where p.file = a.release_file and position(a.fund_as_printed in p.text) > 0) as found
    from {{ ref('special_fund_approvals') }} as a
),

checks as (
    select 'special_funds_add_up' as check_name, file as source_file, quarter_end as period, 'all special funds' as item,
           expected, actual, abs(actual - expected) / nullif(expected, 0) <= 0.005 as passed
    from fund_table

    union all
    select 'special_total_labelled_special', file, quarter_end, total_label, null, null, total_label !~* 'balanced'
    from fund_table

    union all
    select 'special_table_matches_fund_type_line', t.file, t.quarter_end, 'special funds total', l.value, t.expected,
           abs(t.expected - l.value) / l.value <= 0.005
    from fund_table as t
    join fund_type_line as l using (file, quarter_end)

    union all
    select 'fund_types_add_up', file, quarter_end, 'all fund types', expected, actual,
           abs(actual - expected) / nullif(expected, 0) <= 0.005
    from fund_type_sums where expected is not null

    union all
    select 'bulletin_sib_matches_cis_mansa_x', 'mart_industry_quarterly', i.quarter_end, 'Standard Investment Bank',
           c.cis_bn, i.mansa_x_bn, abs(i.mansa_x_bn - c.cis_bn) <= 0.1
    from {{ ref('mart_industry_quarterly') }} as i
    join mansa_cis as c using (quarter_end)

    union all
    select 'quarterly_return_printed_consistently', o.file, o.period_end, o.fund || ' quarter', o.net_return_pct,
           o.return_pct, false
    from odd_printing as o
    union all
    select 'quarterly_return_printed_consistently', files, period_end, fund || ' quarter', low, high, true
    from quarter_printings where values_printed = 1

    union all
    select 'gross_is_net_plus_charge', 'mart_mansa_x_annual', make_date(year, 12, 31), fund, 5, charge_points,
           abs(charge_points - 5) < 0.005
    from {{ ref('mart_mansa_x_annual') }} where gross_return_pct is not null

    union all
    select 'year_is_sum_of_quarters', 'mart_mansa_x_annual', make_date(year, 12, 31), fund, net_return_pct,
           quarters_summed_pct, abs(net_return_pct - quarters_summed_pct) <= 0.02
    from {{ ref('mart_mansa_x_annual') }} where quarters = 4

    union all
    select 'growth_chart_compounds_quarters', file, sheet_period, fund, compounded, printed_ratio,
           abs(printed_ratio - compounded) < 0.0006
    from growth_steps

    union all
    select 'unit_holder_roll_forward', source_file, make_date(year, 12, 31), fund, closing,
           opening + additions + redemptions + surplus + wht, abs(opening + additions + redemptions + surplus + wht - closing) <= 2e6
    from acc where opening is not null and closing is not null

    union all
    select 'unit_holder_note_matches_balance_sheet', source_file, make_date(year, 12, 31), fund, balances, closing,
           abs(closing - balances) <= 2e6
    from acc where closing is not null and balances is not null

    union all
    select 'income_less_charges_is_surplus', source_file, make_date(year, 12, 31), fund, net_surplus,
           income - expenses, abs(income - expenses - net_surplus) <= 2e6
    from acc where income is not null

    union all
    select 'asset_lines_add_up', source_file, make_date(year, 12, 31), fund, total_assets, asset_lines,
           abs(asset_lines - total_assets) <= greatest(2e6, 0.002 * total_assets)
    from acc where total_assets is not null and asset_lines is not null

    union all
    select 'comparative_matches_original', file, make_date(year, 12, 31), fund || ' ' || measure, expected, actual,
           abs(actual - expected) <= 2e6
    from comparatives

    union all
    select 'fact_sheet_size_matches_accounts', 'mart_mansa_x_size', as_of, fund, expected, actual,
           abs(actual - expected) / expected <= 0.005
    from sheet_vs_accounts

    union all
    select 'approval_named_in_release', release_file, null::date, fund_as_printed, null, null, found
    from approvals
)

select
    c.*,
    case when c.passed then 'pass' when k.check_name is not null then 'explained' else 'fail' end as status,
    k.explanation
from checks as c
left join {{ ref('known_source_issues') }} as k
  on k.check_name = c.check_name
 and k.source_file = c.source_file
 and k.period::date is not distinct from c.period
 and (k.item = '' or k.item is null or k.item = c.item)
