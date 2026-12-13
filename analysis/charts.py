"""Draw the special funds article's charts from the warehouse.

Usage: python -I analysis/charts.py docs/charts

Colours: orange for Mansa-X, blue for the rest of the market and for benchmarks, grey for everything else. Every
chart has a plain title and a source line.
"""
import os
import sys
import warnings
from decimal import Decimal
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import psycopg  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import MultipleLocator  # noqa: E402

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

INK, INK_2, RULE = "#191919", "#666666", "#e3e3e0"
BLUE, ORANGE, MUTED, LIGHT, GREY = "#2370cd", "#f47230", "#b6d5f8", "#84b9f3", "#c9c9c6"
RAMP = ["#f4f8fd", "#b6d5f8", "#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"]
CIS = "Source: Capital Markets Authority, quarterly Collective Investment Schemes reports, 2020 to 2026."
CIS_FUNDS = "Source: Capital Markets Authority, CIS reports for March, June, September and December 2025 and June 2026."
SHEETS = "Source: Standard Investment Bank, Mansa-X fact sheets, March 2024 to September 2026."
ACCOUNTS = "Source: Standard Investment Trust Fund, audited financial statements for 2024 and 2025."
RATES = ("Source: Mansa-X fact sheets. Treasury bill: CMA statistical bulletins (Central Bank of Kenya rates). "
         "Inflation and exchange rate: IMF.")
PRESS = "Source: Capital Markets Authority press releases, May 2024 to November 2026."

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.edgecolor": RULE, "figure.dpi": 100, "savefig.dpi": 200,
})


def query(sql):
    with psycopg.connect(host=os.environ["WAREHOUSE_HOST"], port=os.environ["WAREHOUSE_PORT"],
                         dbname=os.environ["WAREHOUSE_DB"], user=os.environ["WAREHOUSE_USER"],
                         password=os.environ["WAREHOUSE_PASSWORD"]) as conn:
        d = pd.read_sql(sql, conn)
    for c in d.columns:
        if c == "as_of" or c.endswith("_as_of"):
            d[c] = pd.to_datetime(d[c])
        elif d[c].map(lambda v: isinstance(v, Decimal)).any():
            d[c] = d[c].astype(float)  # numeric columns arrive as Decimal
    return d


def titles(fig, title, subtitle, source):
    h = fig.get_figheight()
    fig.text(0.02, 1 - 0.12 / h, title, fontsize=14, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.42 / h, subtitle, fontsize=10, color=INK_2, va="top")
    fig.text(0.02, 0.015, source, fontsize=8, color=INK_2, va="bottom")


def plain_axes(ax, grid_axis="y"):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis=grid_axis, color=RULE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def years(ax, step=2):
    ax.xaxis.set_major_locator(mdates.YearLocator(step))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def millions(v, _=None):
    return f"{v / 1e6:,.0f}m"


def quarter(ts):
    return ts.strftime("%b %Y")


def year_ticks(ax, qs, step=1):
    """Label a quarterly grid with years, each tick at the left edge of the year's first quarter."""
    ticks = [i for i, q in enumerate(qs) if q.month == 3 and q.year % step == 0]
    ax.set_xticks(ticks, [qs[i].year for i in ticks])
    ax.tick_params(axis="x", length=4, color=INK_2)


def save(fig, out, name):
    fig.savefig(out / f"{name}.png")
    plt.close(fig)




def qdates(d, col="quarter_end"):
    d[col] = pd.to_datetime(d[col])
    return d


def bn(v, _=None):
    return f"{v:,.0f}bn"


def pct(v, _=None):
    return f"{v:,.0f}%"


# --------------------------------------------------------------------------------------------------
def special_share(out):
    d = qdates(query("select quarter_end, special_bn, special_share from marts.mart_industry_quarterly order by 1"))
    d["share"] = d["special_share"] * 100
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.9, top=0.8, bottom=0.12)
    ax.fill_between(d["quarter_end"], d["share"], color="#fde3d6", linewidth=0)
    ax.plot(d["quarter_end"], d["share"], color=ORANGE, linewidth=2.2)
    for when, text, dy in [("2023-09-30", "Sep 2023: the line almost\ntriples in one quarter", 3),
                           ("2024-09-30", "Sep 2024: Mansa-X enters\nthe CMA's statistics", 3.5)]:
        r = d[d["quarter_end"] == pd.Timestamp(when)].iloc[0]
        ax.annotate(text, (r["quarter_end"], r["share"]), xytext=(r["quarter_end"] - pd.Timedelta(days=420), r["share"] + dy),
                    fontsize=9, color=INK_2, arrowprops=dict(arrowstyle="-", color=INK_2, linewidth=0.8))
    last = d.iloc[-1]
    ax.text(last["quarter_end"] + pd.Timedelta(days=40), last["share"], f"{last['share']:.1f}%\nKSh {last['special_bn']:.0f}bn",
            va="center", fontsize=10, fontweight="bold")
    first = d.iloc[0]
    ax.text(first["quarter_end"] + pd.Timedelta(days=40), first["share"] + 1.6, f"{first['share']:.1f}%", fontsize=10)
    plain_axes(ax)
    years(ax, 1)
    ax.set_ylim(0, 30)
    ax.yaxis.set_major_formatter(pct)
    titles(fig, "Special funds held 5% of unit trust money in 2020 and 27% by June 2026",
           "Special funds' share of all collective investment scheme assets, end of each quarter. Reports before 2024 "
           "call this line \"other funds\"",
           CIS)
    save(fig, out, "special_share")


def special_split(out):
    d = qdates(query("""select quarter_end, mansa_x_bn, special_excl_mansa_x_bn, special_bn from marts.mart_industry_quarterly
                        where mansa_x_bn is not null order by 1"""))
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.78, bottom=0.12)
    x = np.arange(len(d))
    ax.bar(x, d["mansa_x_bn"], color=ORANGE, width=0.62)
    ax.bar(x, d["special_excl_mansa_x_bn"], bottom=d["mansa_x_bn"], color=GREY, width=0.62)
    for i, r in d.iterrows():
        ax.text(i, r["special_bn"] + 4, f"{r['mansa_x_bn'] / r['special_bn']:.0%}", ha="center", fontsize=9,
                color=ORANGE, fontweight="bold")
    ax.set_xticks(x, [q.strftime("%b\n%Y") for q in d["quarter_end"]])
    plain_axes(ax)
    ax.yaxis.set_major_formatter(bn)
    ax.set_ylim(0, 280)
    ax.legend(handles=[Patch(color=ORANGE, label="Standard Investment Bank (Mansa-X)"),
                       Patch(color=GREY, label="Every other special fund")],
              loc="upper left", frameon=False, fontsize=9)
    titles(fig, "Three quarters of the money in special funds sits with one manager",
           "Special fund assets, KSh billion, with Standard Investment Bank's share above each bar",
           "Source: Capital Markets Authority, CIS reports (special funds) and statistical bulletins (scheme assets).")
    save(fig, out, "special_split")


def mansa_x_size(out):
    d = query("""select as_of, source, fund, kes_bn from marts.mart_mansa_x_size where fund in ('KES', 'all') order by 1""")
    d["as_of"] = pd.to_datetime(d["as_of"])
    opening = query("""select value / 1e9 as bn from marts.mart_mansa_x_accounts
                       where fund = 'kes' and year = 2023 and measure = 'opening_balance'""")["bn"].iloc[0]
    acc = pd.concat([pd.DataFrame({"as_of": [pd.Timestamp("2023-01-01")], "kes_bn": [opening]}),
                     d[d["source"] == "audited accounts"][["as_of", "kes_bn"]]])
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fig.subplots_adjust(left=0.07, right=0.74, top=0.8, bottom=0.12)
    ax.axvspan(pd.Timestamp("2022-12-01"), pd.Timestamp("2024-08-15"), color="#f6f6f4", linewidth=0)
    ax.text(pd.Timestamp("2023-01-20"), 190, "Not in the CMA's statistics", fontsize=9, color=INK_2)
    styles = {"audited accounts": dict(color=ORANGE, marker="o", s=60, label="KES fund, audited\naccounts"),
              "fact sheet": dict(color=ORANGE, marker="o", s=30, facecolors="white", label="KES fund, fact sheets"),
              "CIS report": dict(color=BLUE, marker="s", s=28, label="KES fund, CMA\nCIS report"),
              "CMA bulletin (all SIB funds)": dict(color=INK_2, marker="D", s=24, label="All four funds, CMA\nbulletin")}
    ax.plot(acc["as_of"], acc["kes_bn"], color=ORANGE, linewidth=1.4, linestyle=(0, (3, 2)))
    for src, st in styles.items():
        g = d[d["source"] == src] if src != "audited accounts" else acc
        kw = dict(st)
        fc = kw.pop("facecolors", kw["color"])
        ax.scatter(g["as_of"], g["kes_bn"], edgecolors=kw.pop("color"), facecolors=fc, zorder=3, linewidths=1.4, **kw)
    for when, val in [("2023-01-01", opening), ("2023-12-31", None)]:
        r = acc[acc["as_of"] == pd.Timestamp(when)].iloc[0]
        ax.text(r["as_of"] + pd.Timedelta(days=25), r["kes_bn"] + 8, f"{r['kes_bn']:.1f}bn", ha="left", fontsize=9,
                fontweight="bold")
    plain_axes(ax)
    years(ax, 1)
    ax.set_xlim(pd.Timestamp("2022-12-01"), pd.Timestamp("2026-11-30"))
    ax.set_ylim(0, 210)
    ax.yaxis.set_major_formatter(bn)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 0.9), frameon=False, fontsize=9)
    titles(fig, "Mansa-X held KSh 19.5bn before the CMA's statistics counted it",
           "Size of the Mansa-X funds from every source that prints it, KSh billion",
           "Source: Standard Investment Trust Fund accounts and fact sheets; CMA CIS reports and statistical bulletins.")
    save(fig, out, "mansa_x_size")


def fund_sizes(out):
    d = query("""select fund, aum_bn, is_mansa_x from marts.mart_special_funds where quarter_end = '2026-06-30'
                 order by aum_bn desc""")
    top = d.head(15).iloc[::-1]
    rest = d.iloc[15:]
    fig, ax = plt.subplots(figsize=(10, 6.4))
    fig.subplots_adjust(left=0.36, right=0.93, top=0.84, bottom=0.08)
    y = np.arange(len(top))
    ax.barh(y, top["aum_bn"], color=[ORANGE if m else BLUE for m in top["is_mansa_x"]], height=0.66)
    for i, v in zip(y, top["aum_bn"]):
        ax.text(v + 1.5, i, f"{v:,.1f}" if v < 10 else f"{v:,.0f}", va="center", fontsize=9)
    ax.set_yticks(y, top["fund"], fontsize=9)
    plain_axes(ax, "x")
    ax.xaxis.set_major_formatter(bn)
    ax.set_xlim(0, 180)
    others = d[~d["is_mansa_x"] | (d["fund"] != "Mansa-X Special Fund KES")]
    ax.text(60, 4, f"The other {len(rest)} special funds hold\nKSh {rest['aum_bn'].sum():.1f}bn between them",
            fontsize=9.5, color=INK_2)
    titles(fig, "The Mansa-X shilling fund is bigger than the other 41 special funds put together",
           "The largest special funds in June 2026, KSh billion",
           CIS_FUNDS)
    save(fig, out, "fund_sizes")


def fund_strip(out):
    d = qdates(query("select quarter_end, fund, aum_bn, is_mansa_x from marts.mart_special_funds where aum_bn > 0"))
    qs = sorted(d["quarter_end"].unique())
    fig, ax = plt.subplots(figsize=(10, 5.6))
    fig.subplots_adjust(left=0.08, right=0.84, top=0.8, bottom=0.12)
    rng = np.random.default_rng(7)
    for i, q in enumerate(qs):
        g = d[d["quarter_end"] == q]
        jitter = rng.uniform(-0.18, 0.18, len(g))
        ax.scatter(i + jitter, g["aum_bn"], s=26, color=[ORANGE if m else BLUE for m in g["is_mansa_x"]],
                   alpha=0.85, edgecolors="white", linewidths=0.6, zorder=3)
        under = (g["aum_bn"] < 1).sum()
        ax.text(i, 0.00032, f"{under} of {len(g)} under 1bn", ha="center", fontsize=8.5, color=INK_2)
    ax.set_yscale("log")
    ax.axhline(1, color=INK_2, linewidth=0.8, linestyle=(0, (3, 2)))
    ax.text(len(qs) - 0.55, 1.1, "1bn", fontsize=9, color=INK_2)
    ax.set_xticks(range(len(qs)), [pd.Timestamp(q).strftime("%b %Y") for q in qs])
    ax.set_ylim(0.00022, 400)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}bn" if v >= 1 else f"{v * 1000:,.0f}m")
    plain_axes(ax)
    ax.legend(handles=[Patch(color=ORANGE, label="Mansa-X funds"), Patch(color=BLUE, label="Other special funds")],
              loc="upper left", bbox_to_anchor=(1.0, 0.95), frameon=False, fontsize=9)
    titles(fig, "Most special funds are small, and the count keeps growing",
           "Every special fund in the CMA's fund-by-fund tables, KSh, log scale. March 2026 is missing from the archive",
           CIS_FUNDS)
    save(fig, out, "fund_strip")


def approvals(out):
    d = query("""select published, manager, sum(classes) as classes, max(cumulative_classes) as cumulative
                 from marts.mart_special_fund_approvals group by 1, 2 order by 1""")
    d["published"] = pd.to_datetime(d["published"])
    by_day = d.groupby("published").agg(classes=("classes", "sum"), cumulative=("cumulative", "max"),
                                        managers=("manager", lambda m: ", ".join(m))).reset_index()
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.8, bottom=0.12)
    steps_x = [pd.Timestamp("2024-04-01")] + list(by_day["published"]) + [pd.Timestamp("2026-12-13")]
    steps_y = [0] + list(by_day["cumulative"]) + [by_day["cumulative"].iloc[-1]]
    ax.step(steps_x, steps_y, where="post", color=BLUE, linewidth=2)
    ax.scatter(by_day["published"], by_day["cumulative"], color=BLUE, s=22, zorder=3)
    sib = by_day[by_day["managers"].str.contains("Standard Investment Bank")].iloc[0]
    ax.scatter([sib["published"]], [sib["cumulative"]], color=ORANGE, s=60, zorder=4)
    ax.annotate("1 Aug 2024: Mansa-X's four\nfunds among those announced", (sib["published"], sib["cumulative"]),
                xytext=(sib["published"] + pd.Timedelta(days=60), sib["cumulative"] - 14), fontsize=9, color=INK_2,
                arrowprops=dict(arrowstyle="-", color=INK_2, linewidth=0.8))
    for _, r in by_day.iterrows():
        ax.text(r["published"], r["cumulative"] + 2, f"+{int(r['classes'])}", ha="center", fontsize=8, color=INK_2)
    plain_axes(ax)
    ax.xaxis.set_major_locator(mdates.MonthLocator([1, 7]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_ylim(0, 75)
    titles(fig, "The CMA announced 66 special funds and currency classes in 30 months",
           "Special funds named in CMA approval press releases, counting shilling and dollar classes separately, cumulative",
           PRESS + " Karsis's twelve-fund scheme is not counted because the release does not name its special funds.")
    save(fig, out, "approvals")


def quarterly_returns(out):
    d = qdates(query("""select quarter_end, net_return_pct, tbill_91_quarter_pct, inflation_quarter_pct
                        from marts.mart_mansa_x_returns where fund = 'KES' order by 1"""))
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.76, bottom=0.13)
    x = np.arange(len(d))
    ax.bar(x, d["net_return_pct"], color=ORANGE, width=0.64, label="Mansa-X KES, after the charge")
    ax.plot(x, d["tbill_91_quarter_pct"], color=BLUE, linewidth=2, marker="o", markersize=4,
            label="91-day Treasury bill, quarter's share of the annual rate")
    ax.plot(x, d["inflation_quarter_pct"], color=INK_2, linewidth=1.4, linestyle=(0, (3, 2)),
            label="Inflation over the quarter")
    for i, v in zip(x, d["net_return_pct"]):
        ax.text(i, v + 0.12, f"{v:.2f}", ha="center", fontsize=7.5)
    ax.set_xticks(x, [f"Q{q.quarter}\n{q.year}" if q.quarter == 1 or i == 0 else f"Q{q.quarter}"
                      for i, q in enumerate(d["quarter_end"])], fontsize=8.5)
    plain_axes(ax)
    ax.yaxis.set_major_formatter(pct)
    ax.axhline(0, color=INK_2, linewidth=0.8)
    ax.set_ylim(-0.5, 7)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=9)
    titles(fig, "The shilling fund has reported a gain of between 2.6% and 6.1% in every quarter since mid-2022",
           "Quarterly net return of the Mansa-X Special Fund (KES), percent", RATES)
    save(fig, out, "quarterly_returns")


def annual_returns(out):
    d = query("""select year, net_return_pct, tbill_91_avg, inflation_dec from marts.mart_mansa_x_annual
                 where fund = 'KES' order by 1""")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.78, bottom=0.12)
    x = np.arange(len(d))
    w = 0.26
    ax.bar(x - w, d["net_return_pct"], w, color=ORANGE, label="Mansa-X KES, net, as printed")
    ax.bar(x, d["tbill_91_avg"], w, color=BLUE, label="91-day Treasury bill, average rate")
    ax.bar(x + w, d["inflation_dec"].fillna(0), w, color=GREY, label="Inflation, December to December")
    for i, r in d.iterrows():
        ax.text(i - w, r["net_return_pct"] + 0.3, f"{r['net_return_pct']:.2f}", ha="center", fontsize=8)
        ax.text(i, r["tbill_91_avg"] + 0.3, f"{r['tbill_91_avg']:.1f}", ha="center", fontsize=8, color=INK_2)
    ax.set_xticks(x, d["year"])
    plain_axes(ax)
    ax.yaxis.set_major_formatter(pct)
    ax.set_ylim(0, 24)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.02), ncol=3, frameon=False, fontsize=9)
    titles(fig, "Mansa-X's reported return beat the Treasury bill by 4 to 12 points every year",
           "Yearly return, percent. The IMF's price index changes basket in 2019, so inflation starts in 2020", RATES)
    save(fig, out, "annual_returns")


def summed_vs_compounded(out):
    d = query("""select fund, year, net_return_pct, quarters_compounded_pct, gross_return_pct
                 from marts.mart_mansa_x_annual where quarters = 4 order by fund, year""")
    d["label"] = d["fund"] + " fund, " + d["year"].astype(str)
    d = d.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.15, right=0.97, top=0.74, bottom=0.12)
    y = np.arange(len(d))
    ax.hlines(y, d["net_return_pct"], d["quarters_compounded_pct"], color=RULE, linewidth=5)
    ax.scatter(d["net_return_pct"], y, color=ORANGE, s=60, zorder=3, label="Printed: the four quarters added")
    ax.scatter(d["quarters_compounded_pct"], y, color=BLUE, s=60, zorder=3, label="The four quarters compounded")
    ax.scatter(d["gross_return_pct"], y, facecolors="white", edgecolors=INK_2, s=50, zorder=3,
               label="Printed gross (net plus 5 points)")
    for i, r in d.iterrows():
        ax.text(r["quarters_compounded_pct"] + 0.35, i, f"+{r['quarters_compounded_pct'] - r['net_return_pct']:.2f}",
                va="center", fontsize=8.5, color=BLUE)
    ax.set_yticks(y, d["label"])
    plain_axes(ax, "x")
    ax.xaxis.set_major_formatter(pct)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=9)
    titles(fig, "The yearly figure adds the quarters together instead of compounding them",
           "Mansa-X yearly net return as printed and as the same quarters compound, percent", SHEETS)
    save(fig, out, "summed_vs_compounded")


def usd_in_shillings(out):
    d = query("""select year, net_return_pct, usd_fund_in_shillings_pct, kes_per_usd_change_pct
                 from marts.mart_mansa_x_annual where fund = 'USD' and not annualised order by 1""")
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.78, bottom=0.12)
    x = np.arange(len(d))
    w = 0.34
    ax.bar(x - w / 2, d["net_return_pct"], w, color=ORANGE, label="In dollars, as printed")
    ax.bar(x + w / 2, d["usd_fund_in_shillings_pct"], w, color=BLUE, label="In shillings, at the year-end exchange rate")
    for i, r in d.iterrows():
        ax.text(i - w / 2, r["net_return_pct"] + 1, f"{r['net_return_pct']:.1f}%", ha="center", fontsize=9)
        v = r["usd_fund_in_shillings_pct"]
        ax.text(i + w / 2, v + (1 if v >= 0 else -3.2), f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold")
        ax.text(i, -14, f"Shilling per dollar {r['kes_per_usd_change_pct']:+.1f}%", ha="center", fontsize=8.5,
                color=INK_2)
    ax.axhline(0, color=INK_2, linewidth=0.8)
    ax.set_xticks(x, d["year"])
    plain_axes(ax)
    ax.yaxis.set_major_formatter(pct)
    ax.set_ylim(-16, 48)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    titles(fig, "The dollar fund's 12.5% in 2024 was a 7% loss for anyone counting in shillings",
           "Yearly net return of the Mansa-X Special Fund (USD)", RATES)
    save(fig, out, "usd_in_shillings")


def income_sources(out):
    d = query("""select year, income_offshore_bn, income_fair_value_bn, income_government_debt_bn,
                        income_credit_and_deposits_bn, income_other_bn, total_income_bn
                 from marts.mart_mansa_x_kes_year order by 1""")
    parts = [("income_offshore_bn", "Offshore trading", ORANGE), ("income_fair_value_bn", "Fair value gains", "#f9a77c"),
             ("income_government_debt_bn", "Government and sovereign debt", BLUE),
             ("income_credit_and_deposits_bn", "Credit, structured debt and deposits", LIGHT),
             ("income_other_bn", "Other, net", GREY)]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.74, top=0.8, bottom=0.12)
    x = np.arange(len(d))
    pos = np.zeros(len(d))
    neg = np.zeros(len(d))
    for col, label, colour in parts:
        v = d[col].values
        bottom = np.where(v >= 0, pos, neg)
        ax.bar(x, v, bottom=bottom, color=colour, width=0.56, label=label)
        pos += np.where(v >= 0, v, 0)
        neg += np.where(v < 0, v, 0)
    for i, r in d.iterrows():
        ax.text(i, r["total_income_bn"] + 0.35, f"{r['total_income_bn']:.1f}bn\n{r['income_offshore_bn'] / r['total_income_bn']:.0%} offshore",
                ha="center", fontsize=9)
    ax.set_xticks(x, d["year"])
    plain_axes(ax)
    ax.yaxis.set_major_locator(MultipleLocator(5))
    ax.yaxis.set_major_formatter(bn)
    ax.set_ylim(-0.5, 21)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 0.95), frameon=False, fontsize=9)
    titles(fig, "Offshore trading earned three quarters of the shilling fund's income",
           "Income of the Mansa-X Special Fund (KES) by source, KSh billion", ACCOUNTS)
    save(fig, out, "income_sources")


def charge_waterfall(out):
    r = query("select * from marts.mart_mansa_x_kes_year where year = 2025").iloc[0]
    steps = [("Offshore\ntrading", r["income_offshore_bn"]), ("Fair value\ngains", r["income_fair_value_bn"]),
             ("Government\ndebt", r["income_government_debt_bn"]), ("Credit and\ndeposits", r["income_credit_and_deposits_bn"]),
             ("Other, net", r["income_other_bn"])]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.8, bottom=0.14)
    level = 0
    for i, (label, v) in enumerate(steps):
        ax.bar(i, v, bottom=level if v >= 0 else level + v, color=ORANGE if i == 0 else "#f9a77c", width=0.6)
        ax.text(i, level + max(v, 0) + 0.25, f"{v:+.2f}", ha="center", fontsize=9)
        level += v
    n = len(steps)
    ax.bar(n, r["total_income_bn"], color=INK_2, width=0.6)
    ax.text(n, r["total_income_bn"] + 0.25, f"{r['total_income_bn']:.2f}", ha="center", fontsize=9, fontweight="bold")
    ax.bar(n + 1, r["management_charge_bn"], bottom=r["net_surplus_bn"], color=BLUE, width=0.6)
    ax.text(n + 1, r["total_income_bn"] + 0.25, f"-{r['management_charge_bn']:.2f}", ha="center", fontsize=9, color=BLUE,
            fontweight="bold")
    ax.bar(n + 2, r["net_surplus_bn"], color=GREY, width=0.6)
    ax.text(n + 2, r["net_surplus_bn"] + 0.25, f"{r['net_surplus_bn']:.2f}", ha="center", fontsize=9, fontweight="bold")
    ax.set_xticks(range(n + 3), [s[0] for s in steps] + ["Total\nincome", "5%\ncharge", "Left for\ninvestors"], fontsize=9)
    plain_axes(ax)
    ax.yaxis.set_major_locator(MultipleLocator(5))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}bn")
    ax.set_ylim(0, 19.5)
    titles(fig, f"The 5% charge took KSh {r['management_charge_bn']:.1f}bn, a fifth of what the fund earned in 2025",
           "Mansa-X Special Fund (KES), 2025, KSh billion", ACCOUNTS)
    save(fig, out, "charge_waterfall")


def flows(out):
    d = query("select year, opening_bn, additions_bn, redemptions_bn, surplus_bn, unit_holders_bn from marts.mart_mansa_x_kes_year order by 1")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.78, bottom=0.12)
    x = np.arange(len(d))
    w = 0.26
    ax.bar(x - w, d["additions_bn"], w, color=ORANGE, label="Money in")
    ax.bar(x, -d["redemptions_bn"], w, color=BLUE, label="Money out")
    ax.bar(x + w, d["surplus_bn"], w, color=GREY, label="Surplus credited to investors")
    for i, r in d.iterrows():
        ax.text(i - w, r["additions_bn"] + 1.2, f"{r['additions_bn']:.1f}", ha="center", fontsize=9)
        ax.text(i, -r["redemptions_bn"] - 4.5, f"-{r['redemptions_bn']:.1f}", ha="center", fontsize=9)
        ax.text(i + w, r["surplus_bn"] + 1.2, f"{r['surplus_bn']:.1f}", ha="center", fontsize=9)
        ax.text(i, 92, f"{r['opening_bn']:.1f}bn to {r['unit_holders_bn']:.1f}bn", ha="center", fontsize=9.5,
                fontweight="bold")
    ax.axhline(0, color=INK_2, linewidth=0.8)
    ax.set_xticks(x, d["year"])
    plain_axes(ax)
    ax.yaxis.set_major_formatter(bn)
    ax.set_ylim(-30, 100)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.9), frameon=False, fontsize=9)
    titles(fig, "Investors put KSh 77.9bn into the shilling fund in 2025 and took out KSh 23.4bn",
           "Movements in unit holder balances of the Mansa-X Special Fund (KES), KSh billion", ACCOUNTS)
    save(fig, out, "flows")


def asset_mix(out):
    d = query("select year, asset_type, value from marts.mart_mansa_x_assets where fund = 'kes'")
    groups = {"offshore": "Offshore", "government_securities": "Kenyan government and sovereign bonds",
              "sovereign_bonds": "Kenyan government and sovereign bonds", "call_deposits": "Bank deposits and cash",
              "fixed_deposits": "Bank deposits and cash", "cash": "Bank deposits and cash",
              "credit": "Credit and structured debt", "structured_debt": "Credit and structured debt",
              "credit_loss_allowance": "Credit and structured debt", "nse_equities": "Shares, listed and unquoted",
              "unquoted": "Shares, listed and unquoted", "receivables": "Receivables"}
    d["group"] = d["asset_type"].map(groups)
    g = d.groupby(["year", "group"])["value"].sum().unstack(fill_value=0)
    g = g.div(g.sum(axis=1), axis=0) * 100
    order = ["Offshore", "Kenyan government and sovereign bonds", "Bank deposits and cash", "Credit and structured debt",
             "Shares, listed and unquoted", "Receivables"]
    colours = [ORANGE, BLUE, LIGHT, MUTED, "#519ced", GREY]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.72, bottom=0.12)
    yrs = list(g.index)[::-1]
    for i, yr in enumerate(yrs):
        left = 0
        for col, colour in zip(order, colours):
            v = g.loc[yr].get(col, 0)
            ax.barh(i, v, left=left, color=colour, height=0.6, edgecolor="white", linewidth=1.5)
            if v >= 6:
                ax.text(left + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=9,
                        color="white" if colour in (ORANGE, BLUE, "#519ced") else INK)
            left += v
    ax.set_yticks(range(len(yrs)), yrs)
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in zip(order, colours)], loc="lower left",
              bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=9)
    titles(fig, "Between a half and three quarters of the shilling fund's assets were offshore", "",
           ACCOUNTS + " Shares of total assets at 31 December.")
    save(fig, out, "asset_mix")


def geography(out):
    d = query("""select sheet_period, name, weight_pct from marts.mart_mansa_x_portfolio
                 where item = 'geography' and fund = 'KES' order by 1""")
    d["sheet_period"] = pd.to_datetime(d["sheet_period"])
    order = ["Americas", "Africa", "Europe", "Middle East & Asia", "Oceania"]
    colours = [BLUE, ORANGE, LIGHT, MUTED, GREY]
    g = d.pivot(index="sheet_period", columns="name", values="weight_pct")[order]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    fig.subplots_adjust(left=0.12, right=0.97, top=0.72, bottom=0.12)
    periods = list(g.index)[::-1]
    for i, p in enumerate(periods):
        left = 0
        for col, colour in zip(order, colours):
            v = g.loc[p, col]
            ax.barh(i, v, left=left, color=colour, height=0.6, edgecolor="white", linewidth=1.5)
            if v >= 4:
                ax.text(left + v / 2, i, f"{v:.0f}%", ha="center", va="center", fontsize=9,
                        color="white" if colour in (BLUE, ORANGE) else INK)
            left += v
    ax.set_yticks(range(len(periods)), [p.strftime("%b %Y") for p in periods])
    ax.set_xlim(0, 100.5)
    ax.set_xticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    ax.legend(handles=[Patch(color=c, label=l) for l, c in zip(order, colours)], loc="lower left",
              bbox_to_anchor=(0, 1.0), ncol=5, frameon=False, fontsize=9)
    titles(fig, "About half the shilling fund's exposure is to the Americas and a quarter to Africa", "",
           SHEETS + " Only sheets where all five regions could be read.")
    save(fig, out, "geography")


def top_holdings(out):
    d = query("""select holding_rank, name, weight_pct from marts.mart_mansa_x_portfolio
                 where item = 'top_holding' and fund = 'KES' and sheet_period = '2025-12-31' order by holding_rank desc""")
    fig, ax = plt.subplots(figsize=(10, 5.4))
    fig.subplots_adjust(left=0.3, right=0.95, top=0.8, bottom=0.1)
    y = np.arange(len(d))
    company = ~d["name"].str.contains("Fixed Income|Derivatives|S&P|Cash|Futures|VanEck", regex=True)
    ax.barh(y, d["weight_pct"], color=[ORANGE if c else GREY for c in company], height=0.62)
    for i, v in zip(y, d["weight_pct"]):
        ax.text(v + 0.2, i, f"{v:.2f}%", va="center", fontsize=9)
    ax.set_yticks(y, d["name"])
    plain_axes(ax, "x")
    ax.xaxis.set_major_formatter(pct)
    ax.set_xlim(0, 16)
    ax.legend(handles=[Patch(color=ORANGE, label="Single company"), Patch(color=GREY, label="Bonds, index, commodity or cash")],
              loc="lower right", frameon=False, fontsize=9)
    titles(fig, "No single company made up as much as 2% of the shilling fund at the end of 2025",
           "The ten largest holdings of the Mansa-X Special Fund (KES), 31 December 2025, percent of the fund",
           "Source: Standard Investment Bank, Mansa-X fact sheet, fourth quarter 2025.")
    save(fig, out, "top_holdings")


def checks(out):
    d = query("select check_name, status from marts.mart_checks")
    labels = {"special_funds_add_up": "Special funds add up to their total",
              "special_table_matches_fund_type_line": "Fund table matches the fund-type line",
              "special_total_labelled_special": "Total row is labelled as special funds",
              "fund_types_add_up": "Fund types add up to the industry total",
              "bulletin_sib_matches_cis_mansa_x": "Bulletin's SIB line matches the four Mansa-X funds",
              "quarterly_return_printed_consistently": "Every sheet prints the same quarterly return",
              "gross_is_net_plus_charge": "Gross return is net plus 5 points",
              "year_is_sum_of_quarters": "Yearly return is the sum of the quarters",
              "growth_chart_compounds_quarters": "Growth figure compounds the quarters",
              "income_less_charges_is_surplus": "Income less charges is the surplus",
              "asset_lines_add_up": "Asset lines add up to total assets",
              "unit_holder_roll_forward": "Unit holder balances roll forward",
              "unit_holder_note_matches_balance_sheet": "Unit holder note matches the balance sheet",
              "comparative_matches_original": "Comparative figures match the original year",
              "fact_sheet_size_matches_accounts": "Fact sheet size matches the accounts",
              "approval_named_in_release": "Approved fund is named in the release"}
    order = list(labels)
    fig, ax = plt.subplots(figsize=(10.5, 6.6))
    fig.subplots_adjust(left=0.4, right=0.86, top=0.84, bottom=0.07)
    for i, name in enumerate(order):
        g = d[d["check_name"] == name]
        n, ok = len(g), int((g["status"] == "pass").sum())
        fail_w = max((n - ok) / n * 100, 1.2) if n > ok else 0
        ax.barh(i, 100 - fail_w, color=BLUE, height=0.56)
        if fail_w:
            ax.barh(i, fail_w, left=100 - fail_w, color=ORANGE, height=0.56)
        ax.text(101.5, i, f"{ok:,} of {n:,}", va="center", fontsize=9)
    ax.set_yticks(range(len(order)), [labels[o] for o in order], fontsize=9.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(length=0)
    ax.legend(handles=[Patch(color=BLUE, label="Passed"), Patch(color=ORANGE, label="Failed, cause found in the PDF")],
              loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, frameon=False, fontsize=9)
    n_fail = (d["status"] != "pass").sum()
    titles(fig, f"{len(d) - n_fail:,} of {len(d):,} checks pass, and I traced each of the other {n_fail} in the PDFs", "",
           "Source: CMA CIS reports, bulletins and press releases; Standard Investment Bank fact sheets and accounts.")
    save(fig, out, "checks")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/charts")
    out.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[2:])
    for f in [special_share, special_split, mansa_x_size, fund_sizes, fund_strip, approvals, quarterly_returns,
              annual_returns, summed_vs_compounded, usd_in_shillings, income_sources, charge_waterfall, flows,
              asset_mix, geography, top_holdings, checks]:
        if not only or f.__name__ in only:
            f(out)
            print("drew", f.__name__)


if __name__ == "__main__":
    main()
