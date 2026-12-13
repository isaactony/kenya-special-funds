-- The Mansa-X Special Fund (KES) one row per year from its audited accounts: what it earned and from where, what the
-- manager charged, money in and out, and where the assets sat at the year end. Amounts in billions of shillings.
with v as (
    select year, measure, value / 1e9 as bn
    from {{ ref('mart_mansa_x_accounts') }}
    where fund = 'kes'
),

wide as (
    select
        year,
        max(bn) filter (where measure = 'opening_balance') as opening_bn,
        max(bn) filter (where measure = 'additions') as additions_bn,
        -max(bn) filter (where measure = 'redemptions') as redemptions_bn,
        max(bn) filter (where measure = 'surplus') as surplus_bn,
        max(bn) filter (where measure = 'unit_holder_balances') as unit_holders_bn,
        max(bn) filter (where measure = 'total_income') as total_income_bn,
        max(bn) filter (where measure = 'management_charge') as management_charge_bn,
        max(bn) filter (where measure = 'net_surplus') as net_surplus_bn,
        max(bn) filter (where measure = 'income_offshore_trading') as income_offshore_bn,
        max(bn) filter (where measure = 'income_fair_value') as income_fair_value_bn,
        coalesce(max(bn) filter (where measure = 'income_sovereign_debt'), 0)
          + coalesce(max(bn) filter (where measure = 'income_government_securities'), 0) as income_government_debt_bn,
        coalesce(max(bn) filter (where measure in ('income_credit')), 0)
          + coalesce(max(bn) filter (where measure in ('income_structured_debt')), 0)
          + coalesce(max(bn) filter (where measure in ('income_bank_interest')), 0) as income_credit_and_deposits_bn,
        max(bn) filter (where measure = 'total_assets') as total_assets_bn,
        max(bn) filter (where measure = 'asset_offshore') as asset_offshore_bn
    from v
    group by 1
)

select
    *,
    total_income_bn - income_offshore_bn - income_fair_value_bn - income_government_debt_bn
        - income_credit_and_deposits_bn as income_other_bn,
    management_charge_bn / total_income_bn as charge_share_of_income,
    management_charge_bn / ((opening_bn + unit_holders_bn) / 2) as charge_over_average_balances,
    asset_offshore_bn / total_assets_bn as offshore_share_of_assets,
    additions_bn - redemptions_bn as net_inflow_bn,
    redemptions_bn / ((opening_bn + unit_holders_bn) / 2) as redemptions_over_average_balances
from wide
