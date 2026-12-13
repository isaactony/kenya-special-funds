"""Turn the CMA's press releases into text: one row per paragraph, with the release's date and title.

Usage: python -I ingest/extract_press.py [data/raw/cma_press/releases] [data/extracted/press_paragraphs.csv]

The date is the page's datePublished. The body is the entry-content block with tags removed and list items and
paragraphs kept apart. The boilerplate about the Authority at the end of each release is dropped.
"""
import csv
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def paragraphs(page):
    m = re.search(r'<div class="entry-content"[^>]*>(.*?)(?:ENDS|BACKGROUND INFORMATION|</article>)', page, re.S)
    body = m.group(1) if m else ""
    body = re.sub(r"<li[^>]*>", "\n", body)
    body = re.sub(r"</?(p|br|h\d|ol|ul|tr|div)[^>]*>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    for p in body.split("\n"):
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) > 20:
            yield p


def main(raw=ROOT / "data" / "raw" / "cma_press" / "releases", out=ROOT / "data" / "extracted" / "press_paragraphs.csv"):
    raw, out = Path(raw), Path(out)
    rows = []
    for f in sorted(raw.glob("*.html")):
        page = f.read_text(encoding="utf-8", errors="replace")
        date = re.search(r'"datePublished":"(\d{4}-\d{2}-\d{2})', page)
        title = re.search(r"<title>(.*?)</title>", page, re.S)
        for i, p in enumerate(paragraphs(page), start=1):
            rows.append({"file": f.name, "published": date.group(1) if date else "",
                         "title": html.unescape(title.group(1)).split(" - ")[0].strip() if title else "",
                         "paragraph": i, "text": p})
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["file", "published", "title", "paragraph", "text"])
        w.writeheader(); w.writerows(rows)
    print(f"{len(rows)} paragraphs from {len({r['file'] for r in rows})} releases -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
