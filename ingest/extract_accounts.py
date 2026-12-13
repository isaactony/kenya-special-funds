"""Pull every line with an amount out of the Standard Investment Trust Fund's audited accounts.

Usage: python -I ingest/extract_accounts.py [data/raw/sib] [data/extracted/accounts_lines.csv]

The accounts cover the trust's Mansa-X sub-funds one after another: statements first, then notes. pdftotext
-layout keeps each line's label and its two columns (this year, last year), so a line is kept when it ends in one
or two amounts. Each line is tagged with the sub-fund heading above it, the statement or note it sits under and
its line number, and the amounts are kept as printed: brackets for negatives, a dash for nil. Deciding which
label means what is left to the dbt seed account_lines.
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AMOUNT = r"\(?-?[\d,]+(?:\.\d+)?\)?|-"
ONLY_AMOUNTS = re.compile(rf"^\s{{20,}}(?:{AMOUNT})(?:\s{{2,}}(?:{AMOUNT}))?\s*$")
LINE = re.compile(rf"^\s*(?P<label>.*?[A-Za-z)].*?)\s{{2,}}(?P<a>{AMOUNT})(?:\s{{2,}}(?P<b>{AMOUNT}))?\s*$")
FUND = re.compile(r"^\s*MANSA\s*X\s+(?P<shariah>SHARIAH\s+)?SPECIAL\s+FUND\s*\((?P<ccy>KES|USD)\)", re.I)
STATEMENT = re.compile(r"STATEMENT OF (COMPREHENSIVE INCOME|FINANCIAL POSITION|CHANGES IN UNIT ?HOLDER|CASH ?FLOWS?)", re.I)
NOTE = re.compile(r"^\s*(?P<no>\d{1,2})\s*(?P<sub>\([ivx]+\))?\.?\s+(?P<title>[A-Za-z][A-Za-z ,/&()'’-]{3,80}?)(?:\s{2,}(?:KES|USD)\s+(?:KES|USD))?\s*$")


def main(raw=ROOT / "data" / "raw" / "sib", out=ROOT / "data" / "extracted" / "accounts_lines.csv"):
    raw, out = Path(raw), Path(out)
    fields = ["file", "year", "page", "line", "fund", "context", "note", "label", "amount_count",
              "current_text", "prior_text"]
    n = 0
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        for pdf in sorted(raw.glob("accounts_*.pdf")):
            year = int(re.search(r"(\d{4})", pdf.stem).group(1))
            text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
            fund, context, note = "", "", ""
            for page_no, page in enumerate(text.split("\f"), start=1):
                previous = before = ""
                for line_no, line in enumerate(page.splitlines(), start=1):
                    # a label that wraps puts its amounts alone on the next line, so give them the wrapped text
                    if ONLY_AMOUNTS.match(line) and re.search(r"[A-Za-z]{3}", previous) and not LINE.match(previous):
                        line = previous.rstrip() + "   " + line.strip()
                    before, previous = previous, line
                    if m := FUND.match(line):
                        fund = f"{'shariah_' if m.group('shariah') else ''}{m.group('ccy').lower()}"
                    if m := STATEMENT.search(line):
                        context, note = m.group(0).lower().replace("unitholder", "unit holder"), ""
                        continue
                    if m := NOTE.match(line):
                        note = m.group("no") + (m.group("sub") or "")
                        title = m.group("title").strip()
                        if title[0].islower():
                            # a heading that wraps starts its second line with the note number
                            title = before.strip() + " " + title
                        context = title.lower()
                        continue
                    m = LINE.match(line)
                    if not m or not fund:
                        continue
                    label = re.sub(r"\s+", " ", m.group("label")).strip()
                    if re.fullmatch(r"(Notes?|KES|USD|\d{4})( \d{4})?", label) or re.fullmatch(r"[\d\s]+", label):
                        continue
                    w.writerow({"file": pdf.name, "year": year, "page": page_no, "line": line_no, "fund": fund,
                                "context": context, "note": note, "label": label,
                                "amount_count": 2 if m.group("b") else 1,
                                "current_text": m.group("a"), "prior_text": m.group("b") or ""})
                    n += 1
    print(f"{n} lines -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
