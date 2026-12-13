"""Download everything the special funds project uses.

- ingest/cis_reports.csv: the CMA's quarterly Collective Investment Schemes reports, from the Internet Archive's
  copies (cmarcp.or.ke's TLS certificate expired in October 2026; the id_ form of a Wayback URL returns the
  original bytes).
- ingest/cma_documents.csv: the CMA's quarterly statistical bulletins, for scheme assets back to 2016.
- ingest/sib_documents.csv: Standard Investment Bank's published Mansa-X fact sheets, the audited accounts of the
  Standard Investment Trust Fund and two investor presentations, all linked from sib.co.ke.
- The CMA's press releases: every page of https://www.cma.or.ke/category/press-release/ and each release on it,
  saved as HTML, with ingest/cma_press_releases.csv written as the manifest.
- The Capital Markets (Collective Investment Schemes) Regulations, 2023, from cma.or.ke.
- IMF monthly series for Kenya: interest rates, consumer prices and the shilling's rate against the dollar.

Usage: python -I ingest/download.py [--record] [--only cma|cis|sib|press|imf]

PDFs are checked against the SHA-256 in their manifest. With --record, missing hashes and sizes are filled in from
what was downloaded. Files already present with the right hash are not fetched again.
"""
import csv
import hashlib
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFESTS = {ROOT / "ingest" / "cma_documents.csv": ("cma", "url"),
             ROOT / "ingest" / "cis_reports.csv": ("cis", "wayback_url"),
             ROOT / "ingest" / "sib_documents.csv": ("sib", "url")}
UA = "kenya-special-funds/1.0 (portfolio data project)"
REGULATIONS = ("regulations/cis_regulations_2023.pdf",
               "https://www.cma.or.ke/download/34/regulations/5017/"
               "the-capital-markets-collective-investment-schemes-regulations-2023.pdf")
PRESS_LIST = "https://www.cma.or.ke/category/press-release/"
IMF_BASE = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/"
IMF = {
    "imf/ken_interest_rates_monthly.json": IMF_BASE + "MFS_IR/+/KEN.*.M?attributes=dsd&measures=all",
    "imf/ken_cpi_monthly.json": IMF_BASE + "CPI/+/KEN.CPI._T.IX.M?dimensionAtObservation=TIME_PERIOD"
                                           "&attributes=dsd&measures=all",
    # shillings per dollar, monthly average (PA_RT) and end of month (EOP_RT)
    "imf/ken_usd_rate_monthly.json": IMF_BASE + "ER/+/KEN.XDC_USD.*.M?dimensionAtObservation=TIME_PERIOD"
                                                "&attributes=dsd&measures=all",
}


def fetch(url, path, accept=None, pause=0):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = r.read()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            time.sleep(pause)
            return data
        except Exception as e:  # the CMA site is slow and sometimes drops connections
            print(f"  retry {attempt + 1} for {path.name}: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    sys.exit(f"could not fetch {url}")


def pdf_manifests(record, only):
    for manifest, (folder, url_column) in MANIFESTS.items():
        if only and folder != only:
            continue
        rows = list(csv.DictReader(open(manifest)))
        for r in rows:
            path = RAW / folder / r["file"]
            if path.exists() and r["sha256"] and hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"]:
                continue
            data = fetch(r[url_column], path, pause=1)
            if not data.startswith(b"%PDF"):
                sys.exit(f"{r['file']} is not a PDF")
            digest = hashlib.sha256(data).hexdigest()
            if r["sha256"] and digest != r["sha256"]:
                sys.exit(f"{r['file']}: hash {digest} does not match the manifest")
            r["bytes"], r["sha256"] = len(data), digest
            print(f"{r['file']}: {len(data):,} bytes", flush=True)
        if record:
            with open(manifest, "w", newline="") as f:
                w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)


def press_releases():
    """Walk the press release listing until a page has no releases, then fetch each release once."""
    folder = RAW / "cma_press"
    links, page = [], 1
    while True:
        url = PRESS_LIST if page == 1 else f"{PRESS_LIST}page/{page}/"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300) as r:
                data = r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:  # past the last page of the listing
                break
            raise
        (folder / "listing").mkdir(parents=True, exist_ok=True)
        (folder / "listing" / f"page_{page:03d}.html").write_bytes(data)
        time.sleep(1)
        html = data.decode("utf-8", "replace")
        found = re.findall(r'<h2 class="post-title entry-title"><a href="(https://www\.cma\.or\.ke/[^"]+)"', html)
        if not found:
            break
        links += [u for u in found if u not in links]
        page += 1
    rows = []
    for u in links:
        slug = u.rstrip("/").rsplit("/", 1)[-1][:120]
        path = folder / "releases" / f"{slug}.html"
        data = path.read_bytes() if path.exists() else fetch(u, path, pause=1)
        rows.append({"file": path.name, "url": u, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    with open(ROOT / "ingest" / "cma_press_releases.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"press releases: {len(rows)} from {page - 1} listing pages", flush=True)


def main(record=False, only=None):
    if only in (None, "cma", "cis", "sib"):
        pdf_manifests(record, only)
    if only in (None, "press"):
        name, url = REGULATIONS
        if not (RAW / name).exists():
            data = fetch(url, RAW / name)
            print(f"{name}: {len(data):,} bytes", flush=True)
        press_releases()
    if only in (None, "imf"):
        for name, url in IMF.items():
            data = fetch(url, RAW / name, accept="application/json")
            print(f"{name}: {len(data):,} bytes", flush=True)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    main(record="--record" in sys.argv, only=only)
