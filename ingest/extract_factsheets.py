"""Pull the figures out of Standard Investment Bank's Mansa-X fact sheets.

Usage: python -I ingest/extract_factsheets.py [data/raw/sib] [data/extracted/factsheet_items.csv]

Most of what a fact sheet says is printed as labels on charts, so this works from word positions
(pdftotext -bbox) rather than from the text flow:

- quarterly returns: each percentage label is matched to the quarter label under its bar, which sits within a
  few points of it horizontally. A label with no quarter under it (the "average since inception" note) is left
  out.
- annual returns: each year on the 12-month performance chart has two bars, net and gross, printed just above
  and below the year.
- top ten holdings and geographic split: label and percentage on the same line.

The KES fund fills the top half of the performance page and the USD fund the bottom half. Terms (assets,
minimum investment, charges, hurdle rate) come from the text of the first page. Every row keeps the page and
position it came from.
"""
import csv
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
XH = "{http://www.w3.org/1999/xhtml}"
PCT = re.compile(r"-?\d+(?:\.\d+)?%")
YEAR = re.compile(r"(20[12]\d)(\*?)")


def pages(pdf):
    xml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True).stdout
    xml = re.sub(r"<!DOCTYPE[^>]*>", "", xml).replace("&", "&amp;").replace("&amp;amp;", "&amp;")
    for n, page in enumerate(ET.fromstring(xml.encode()).iter(XH + "page"), start=1):
        words = []
        for w in page.iter(XH + "word"):
            x0, y0, x1, y1 = (float(w.get(k)) for k in ("xMin", "yMin", "xMax", "yMax"))
            words.append({"x": x0, "y": y0, "xc": (x0 + x1) / 2, "x1": x1, "text": (w.text or "").strip()})
        yield n, float(page.get("height")), words


def fund_of(word, height, split):
    return "KES" if word["y"] < split else "USD"


def usd_split(words, height):
    """The USD half starts at its heading. Fall back to the middle of the page."""
    for i, w in enumerate(words):
        if w["text"] == "USD" and i >= 2 and words[i - 1]["text"] == "-" and words[i - 2]["text"] == "FUND":
            return w["y"] - 5
    return height / 2


def axis_labels(words):
    """Quarter labels under a bar chart. Some sheets print them flat ("Q4 2025"), others rotated, where each
    character or pair of characters is its own word stacked up and to the right of the Q. Either way the label
    is rebuilt as Qn yyyy, keeping the x of its Q."""
    labels = []
    for i, w in enumerate(words):
        if not re.fullmatch(r"Q[1-4]?", w["text"]):
            continue
        if i + 1 < len(words) and re.fullmatch(r"20\d\d", words[i + 1]["text"]) and abs(words[i + 1]["y"] - w["y"]) < 2:
            text = w["text"] + words[i + 1]["text"]
        else:
            stack = [v for v in words if 0 < w["y"] - v["y"] <= 12 and 0 < v["x"] - w["x"] <= 15
                     and re.fullmatch(r"\d{1,2}", v["text"])]
            text = w["text"] + "".join(v["text"] for v in sorted(stack, key=lambda v: -v["y"]))
        m = re.fullmatch(r"Q([1-4])(20\d\d)", text)
        if m:
            labels.append({"label": f"Q{m.group(1)} {m.group(2)}", "x": w["x"], "y": w["y"]})
    return labels


def quarterly_returns(words, page, height, split):
    rows = []
    rows_by_y = {}
    for a in axis_labels(words):
        rows_by_y.setdefault((fund_of(a, height, split), round(a["y"])), []).append(a)
    # one chart per fund: its axis is the fullest row of labels (some sheets carry a second, partial copy)
    best = {}
    for (fund, y), axis in sorted(rows_by_y.items(), key=lambda kv: kv[0][1]):
        if len(axis) >= 3 and len(axis) > len(best.get(fund, [])):
            best[fund] = axis
    for fund, axis in best.items():
        axis = sorted(axis, key=lambda a: a["x"])
        y_axis = min(a["y"] for a in axis)
        right = axis[-1]["x"] + 15
        bars = sorted((w for w in words if PCT.fullmatch(w["text"]) and 0 < y_axis - w["y"] < 130
                       and axis[0]["x"] - 5 <= w["x"] <= right), key=lambda w: w["x"])
        if len(bars) != len(axis):
            print(f"  page {page} {fund}: {len(bars)} bar labels for {len(axis)} quarters, skipped", flush=True)
            continue
        for a, w in zip(axis, bars):
            rows.append({"page": page, "fund": fund, "item": "quarterly_net_return", "label": a["label"],
                         "value_text": w["text"], "x": round(w["x"]), "y": round(w["y"])})
    return rows


def annual_returns(words, page, height, split):
    rows = []
    for w in words:
        m = YEAR.fullmatch(w["text"])
        if not m or not (200 <= w["x"] <= 240):
            continue
        bars = [v for v in words if PCT.fullmatch(v["text"]) and 245 <= v["x"] <= 310 and abs(v["y"] - w["y"]) <= 8]
        if len(bars) != 2:
            continue
        net, gross = sorted(bars, key=lambda v: float(v["text"].rstrip("%")))
        for item, v in (("annual_net_return", net), ("annual_gross_return", gross)):
            rows.append({"page": page, "fund": fund_of(w, height, split), "item": item,
                         "label": m.group(1) + (" annualised" if m.group(2) else ""),
                         "value_text": v["text"], "x": round(v["x"]), "y": round(v["y"])})
    return rows


def holdings(words, page, height, split):
    rows = []
    for i, w in enumerate(words):
        if not re.fullmatch(r"\d{1,2}\.", w["text"]) or w["x"] > 45:
            continue
        line = [v for v in words if abs(v["y"] - w["y"]) <= 2 and 45 < v["x"] < 200]
        pct = [v for v in line if PCT.fullmatch(v["text"])]
        if not pct:
            continue
        name = " ".join(v["text"] for v in sorted(line, key=lambda v: v["x"]) if v is not pct[0])
        rows.append({"page": page, "fund": fund_of(w, height, split), "item": "top_holding",
                     "label": f"{int(w['text'][:-1]):02d} {name}", "value_text": pct[0]["text"],
                     "x": round(pct[0]["x"]), "y": round(pct[0]["y"])})
    return rows


REGIONS = ["Americas", "Africa", "Europe", "Middle", "Oceania", "Asia"]


def geography(words, page, height, split):
    rows = []
    for w in words:
        if w["text"] not in REGIONS or not (310 <= w["x"] <= 360):
            continue
        if w["text"] == "Asia" and any(v["text"] == "Middle" and abs(v["y"] - w["y"]) <= 2 for v in words):
            continue
        label = "Middle East & Asia" if w["text"] == "Middle" else w["text"]
        bars = [v for v in words if PCT.fullmatch(v["text"]) and v["x"] >= 360 and abs(v["y"] - w["y"]) <= 4]
        if bars:
            v = min(bars, key=lambda v: abs(v["y"] - w["y"]))
            rows.append({"page": page, "fund": fund_of(w, height, split), "item": "geography", "label": label,
                         "value_text": v["text"], "x": round(v["x"]), "y": round(v["y"])})
    return rows


TERMS = [
    ("aum", r"AUM\s+(KES\s*[\d.,]+\s*Bn)\s+(USD\s*[\d.,]+\s*Mn)"),
    ("minimum_investment", r"Minimum Investment\s+(KES\s*[\d,]+)\s+(USD\s*[\d,]+)"),
    ("minimum_top_up", r"Minimum Top-?up\s+(KES\s*[\d,]+)\s+(USD\s*[\d,]+)"),
    ("lock_in", r"Lock-?in Period\s+(\d+\s*Months?)\s+(\d+\s*Months?)"),
    ("financial_services_charge", r"Financial Services Charges?\s+(\d+%[^\n]*?pro\s*rated)\s+(\d+%[^\n]*?pro\s*rated)"),
    ("performance_charge", r"Performance Charges?\s+(\d+%\s*above\s*hurdle)\s+(\d+%\s*above\s*hurdle)"),
    ("hurdle_rate", r"Hurdle Rate is\s*(\d+%)\s+\*?Hurdle Rate is\s*(\d+%)"),
    ("inception", r"Fund\s+Inception\s+(\w+\s+\d{4})\s+(\w+\s+\d{4})"),
    ("redemption_charge", r"Redemption Charges?\s+(\d+%)\s+(\d+%)"),
]


def terms(pdf):
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    flat = re.sub(r"\s+", " ", text)
    rows = []
    for item, pattern in TERMS:
        m = re.search(pattern, flat, flags=re.I)
        if m:
            for fund, value in zip(("KES", "USD"), m.groups()):
                rows.append({"page": 1, "fund": fund, "item": item, "label": "", "value_text": value.strip(),
                             "x": "", "y": ""})
    # The growth charts print one closing value each: a KES 1,000,000 investment from January 2019 and a USD 10,000
    # investment from November 2022, both to the sheet's date. Their positions vary, so take the first number of
    # each shape on the sheet.
    for fund, pattern in (("KES", r"(?<![\d,.])(\d{1,2},\d{3},\d{3}\.\d{2})(?![\d,])"),
                          ("USD", r"(?<![\d,.])(\d{2},\d{3}\.\d{2})(?![\d,])")):
        m = re.search(pattern, flat)
        if m:
            rows.append({"page": 2, "fund": fund, "item": "growth_of_1m" if fund == "KES" else "growth_of_10k",
                         "label": "from inception to sheet date", "value_text": m.group(1), "x": "", "y": ""})
    m = re.search(r"average annual net return.{0,60}?incep-?\s*tion\s+is\s+(\d+\.\d+%)", flat, flags=re.I)
    if m:
        rows.append({"page": 2, "fund": "KES", "item": "average_annual_net_return_since_inception", "label": "",
                     "value_text": m.group(1), "x": "", "y": ""})
    return rows


def main(raw=ROOT / "data" / "raw" / "sib", out=ROOT / "data" / "extracted" / "factsheet_items.csv"):
    raw, out = Path(raw), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["file", "page", "fund", "item", "label", "value_text", "x", "y"]
    total = 0
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        for pdf in sorted(raw.glob("factsheet_*.pdf")):
            rows = terms(pdf)
            for n, height, words in pages(pdf):
                split = usd_split(words, height)
                for fn in (quarterly_returns, annual_returns, holdings, geography):
                    rows += fn(words, n, height, split)
            for r in rows:
                w.writerow({"file": pdf.name, **r})
            total += len(rows)
            counts = {}
            for r in rows:
                counts[r["item"]] = counts.get(r["item"], 0) + 1
            print(pdf.name, counts)
    print(f"{total} rows -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
