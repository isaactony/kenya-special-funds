"""Export the article's download files from the marts. Usage: python -I analysis/export_csv.py <out dir>"""
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

EXPORTS = {
    "industry_quarterly": """select quarter_end, round(total_aum_bn, 3) as total_aum_bn, round(special_bn, 3) as special_bn,
        round(special_share, 5) as special_share, round(mansa_x_bn, 3) as mansa_x_bn,
        round(special_excl_mansa_x_bn, 3) as special_excl_mansa_x_bn from marts.mart_industry_quarterly order by quarter_end""",
    "special_funds": """select quarter_end, manager, fund, currency, round(aum_bn, 4) as aum_bn,
        round(share_of_special, 5) as share_of_special, rank_in_quarter, source_file
        from marts.mart_special_funds order by quarter_end, rank_in_quarter""",
    "special_fund_approvals": """select published, manager, fund_as_printed, classes, approval, release_title, release_file
        from marts.mart_special_fund_approvals order by published, manager""",
    "mansa_x_quarterly_returns": """select fund, quarter_end, net_return_pct, printings, round(tbill_91_quarter_pct, 3) as tbill_91_quarter_pct,
        round(inflation_quarter_pct, 3) as inflation_quarter_pct, round(kes_per_usd_change_pct, 3) as kes_per_usd_change_pct
        from marts.mart_mansa_x_returns order by fund, quarter_end""",
    "mansa_x_annual_returns": """select fund, year, net_return_pct, gross_return_pct, annualised, quarters,
        round(quarters_compounded_pct, 3) as quarters_compounded_pct, round(tbill_91_avg, 3) as tbill_91_avg,
        round(inflation_dec, 3) as inflation_dec, round(usd_fund_in_shillings_pct, 3) as usd_fund_in_shillings_pct
        from marts.mart_mansa_x_annual order by fund, year""",
    "mansa_x_accounts": """select fund, currency, year, measure, description, value, column_printed, source_file, page
        from marts.mart_mansa_x_accounts order by fund, year, measure""",
    "mansa_x_size": """select as_of, source, fund, amount, round(kes_bn, 4) as kes_bn from marts.mart_mansa_x_size order by as_of, source""",
    "mansa_x_portfolio": """select sheet_period, fund, item, holding_rank, name, weight_pct, source_file
        from marts.mart_mansa_x_portfolio order by sheet_period, fund, item, holding_rank""",
    "checks": "select * from marts.mart_checks order by check_name, period, source_file",
}


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with psycopg.connect(host=os.environ["WAREHOUSE_HOST"], port=os.environ["WAREHOUSE_PORT"], dbname=os.environ["WAREHOUSE_DB"],
                         user=os.environ["WAREHOUSE_USER"], password=os.environ["WAREHOUSE_PASSWORD"]) as conn:
        for name, sql in EXPORTS.items():
            with conn.cursor() as cur, open(out / f"{name}.csv", "wb") as f:
                with cur.copy(f"copy ({sql}) to stdout with csv header") as copy:
                    for chunk in copy:
                        f.write(chunk)
            print(name, sum(1 for _ in open(out / f"{name}.csv")) - 1, "rows", (out / f"{name}.csv").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1])
