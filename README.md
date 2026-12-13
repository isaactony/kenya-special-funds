# Kenya's special funds and Mansa-X

Special funds are the newest kind of unit trust in Kenya. The Capital Markets (Collective Investment Schemes)
Regulations 2023 let them hold up to 80% in alternative assets, borrow at a ratio the manager sets, and put up to 25%
with a single counterparty, in return for a KSh 100,000 minimum and the word "special" in their name. This project
rebuilds every figure the Capital Markets Authority has published on them, every special fund approval it has
announced, and the fact sheets and audited accounts of the largest one, Standard Investment Bank's Mansa-X.

Write-up: https://isaactony.github.io/projects/kenya-special-funds/

## Sources

| Data | Source | Licence |
| --- | --- | --- |
| Quarterly statistical bulletins (70) | Capital Markets Authority, https://www.cma.or.ke | CMA terms |
| Quarterly Collective Investment Schemes reports, Q2 2019 to Q2 2026 (27) | CMA, cmarcp.or.ke, fetched from the Internet Archive | CMA terms |
| Press releases (80 pages, 11 announcing special funds) | CMA, https://www.cma.or.ke/category/press-release/ | CMA terms |
| Capital Markets (Collective Investment Schemes) Regulations 2023 | CMA | Kenya Law |
| Mansa-X fact sheets (7), audited accounts for 2024 and 2025, two presentations | Standard Investment Bank, https://sib.co.ke | SIB terms |
| Interest rates, consumer prices and the shilling's dollar rate, monthly | IMF MFS_IR, CPI and ER datasets (SDMX 3.0 API) | IMF terms |

The documents are not in this repository. `ingest/cma_documents.csv`, `ingest/cis_reports.csv`,
`ingest/sib_documents.csv` and `ingest/cma_press_releases.csv` list every document with its URL, size and SHA-256,
and `data/raw/SHA256SUMS` lists every file used.

## How it fits together

- `ingest/download.py` fetches the documents and the IMF series and checks each file against its hash.
- `ingest/extract_bulletins.py` and `ingest/extract_cis.py` read the CMA's tables with `pdftotext -layout`: every
  scheme's assets, the split by fund type, every fund in the fund-by-fund tables and the interest rates.
- `ingest/extract_press.py` keeps each press release as paragraphs, so a special fund approval can be traced to the
  sentence that announced it.
- `ingest/extract_factsheets.py` reads the Mansa-X fact sheets: quarterly and yearly returns from the bar charts,
  fund size, fees, minimums, the growth of KES 1,000,000 and USD 10,000, regions and top holdings.
- `ingest/extract_accounts.py` reads the audited accounts line by line with the note number, the current and prior
  year columns and the heading above each line. Labels that wrap onto a second line are rejoined.
- `ingest/load_raw.py` loads everything into a `raw` schema and skips files whose hash hasn't changed.
- `dbt/` builds everything else in Postgres 16:
  - seeds map each CIS row to a manager and fund (`special_fund_patterns`), each account line to a measure
    (`account_line_map`), transcribe every approval from the press releases (`special_fund_approvals`) and explain
    every known problem in the source (`known_source_issues`)
  - `stg_sib__account_lines` moves note numbers out of the amount columns and dates the stacked "statement of
    changes" blocks by the year printed inside each block
  - `int_sib__account_values` picks each figure from the face of the statements when they itemise it and from the
    notes when they don't, and keeps the prior-year column so 2023 comes from the 2024 report
  - `mart_industry_quarterly`, `mart_special_funds`, `mart_special_concentration`, `mart_mansa_x_returns`,
    `mart_mansa_x_annual`, `mart_mansa_x_accounts`, `mart_mansa_x_kes_year`, `mart_mansa_x_assets`,
    `mart_mansa_x_portfolio`, `mart_mansa_x_size` and `mart_special_fund_approvals` answer the questions in the
    write-up
  - `mart_checks` has one row per check (fund types add up, each approval appears in its release, gross is net plus
    the charge, the yearly return is the sum of the quarters, the growth figure compounds the quarters, income less
    charges is the surplus, unit holder balances roll forward, comparatives match the year before) with a status
    and a reason for each failure
- 27 tests fail the build if any check fails without an explanation, if a document is missing from a manifest, if a
  CIS row matches no fund pattern or two, if a fund, return or audited figure appears twice, or if the shilling
  fund's income sources don't add up to its total income.
- `metabase/` defines five dashboards as YAML and deploys them through the Metabase API.
- `analysis/charts.py` draws the article's charts and `analysis/export_csv.py` writes its download files.

## Running it

```bash
docker compose up -d
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -I ingest/download.py
.venv/bin/python -I ingest/extract_bulletins.py
.venv/bin/python -I ingest/extract_cis.py
.venv/bin/python -I ingest/extract_press.py
.venv/bin/python -I ingest/extract_factsheets.py
.venv/bin/python -I ingest/extract_accounts.py
.venv/bin/python -I ingest/load_raw.py
set -a && . ./.env && set +a && (cd dbt && ../.venv/bin/dbt build --profiles-dir .)
.venv/bin/python -I metabase/connect.py
.venv/bin/python -I metabase/deploy.py --prune
.venv/bin/python -I analysis/charts.py docs/charts
.venv/bin/python -I analysis/export_csv.py docs/data
```

Needs `pdftotext` (poppler). `.env` needs `WAREHOUSE_PASSWORD`, `METABASE_READER_PASSWORD`, `MB_URL` and
`MB_API_KEY`.

Nothing here is investment advice. The returns are the ones Standard Investment Bank printed, checked against each
other and against its audited accounts.
