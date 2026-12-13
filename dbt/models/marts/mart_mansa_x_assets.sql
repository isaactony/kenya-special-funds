-- What each Mansa-X sub-fund held at each year end, by type, from the audited balance sheet (2023, 2024) or the
-- notes behind it (2025).
select
    fund,
    year,
    replace(measure, 'asset_', '') as asset_type,
    description,
    value,
    value / sum(value) over (partition by fund, year) as share
from {{ ref('mart_mansa_x_accounts') }}
where measure like 'asset\_%' and value <> 0
