"""Fund holdings from SEC Form N-PORT data sets (public information, free to reuse; the SEC asks for citation).

The SEC publishes quarterly ZIPs of tab-separated tables (https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets).
Download one in a browser (the SEC blocks scripted downloads) and point scripts/import_nport.py at the ZIP or
at the folder it was extracted into. Tables used (field names from the SEC readme):

    SUBMISSION            ACCESSION_NUMBER, SUB_TYPE, REPORT_DATE, FILING_DATE
    FUND_REPORTED_INFO    ACCESSION_NUMBER, SERIES_NAME, SERIES_ID
    FUND_REPORTED_HOLDING ACCESSION_NUMBER, HOLDING_ID, ISSUER_NAME, ISSUER_CUSIP, PERCENTAGE, ASSET_CAT, PAYOFF_PROFILE, ...
    IDENTIFIERS           HOLDING_ID, IDENTIFIER_ISIN, IDENTIFIER_TICKER

N-PORT has no exchange field, and tickers are empty for these funds, so holdings are identified by ISIN
(see backend/figi.py for turning an ISIN into a price symbol).
"""
import csv
import io
import os
import zipfile
from contextlib import contextmanager

from . import figi

csv.field_size_limit(10 ** 9)

# ETF -> (EDGAR series id, fund name, OpenFIGI exchange codes of the home market, in order of preference).
# Series ids were looked up in the 2026 Q3 data set. SPY is a unit investment trust and does not file N-PORT,
# so the United States uses the iShares Core S&P 500 ETF, which tracks the same index.
FUNDS = {
    "SPY": ("S000004310", "iShares Core S&P 500 ETF (same index as SPY; SPY does not file N-PORT)", ["US"]),
    "EWC": ("S000004265", "iShares MSCI Canada ETF", ["CT"]),
    "EWW": ("S000004251", "iShares MSCI Mexico ETF", ["MM"]),
    "EWZ": ("S000004264", "iShares MSCI Brazil ETF", ["BZ"]),
    "EWU": ("S000046586", "iShares MSCI United Kingdom ETF", ["LN"]),
    "EWQ": ("S000004267", "iShares MSCI France ETF", ["FP"]),
    "EWP": ("S000004256", "iShares MSCI Spain ETF", ["SM"]),
    "EWN": ("S000004252", "iShares MSCI Netherlands ETF", ["NA"]),
    "EWG": ("S000004269", "iShares MSCI Germany ETF", ["GY"]),
    "EWL": ("S000004260", "iShares MSCI Switzerland ETF", ["SW"]),
    "EWI": ("S000004248", "iShares MSCI Italy ETF", ["IM"]),
    "EWD": ("S000004259", "iShares MSCI Sweden ETF", ["SS"]),
    "TUR": ("S000018073", "iShares MSCI Turkey ETF", ["TI"]),
    "EIS": ("S000021462", "iShares MSCI Israel ETF", ["IT"]),
    "KSA": ("S000047939", "iShares MSCI Saudi Arabia ETF", ["AB"]),
    "EZA": ("S000004255", "iShares MSCI South Africa ETF", ["SJ"]),
    "INDA": ("S000034702", "iShares MSCI India ETF", ["IN"]),
    "FXI": ("S000004364", "iShares China Large-Cap ETF", ["HK"]),
    "EWY": ("S000004258", "iShares MSCI South Korea ETF", ["KS", "KQ"]),
    "EWJ": ("S000004249", "iShares MSCI Japan ETF", ["JT"]),
    "EWT": ("S000004261", "iShares MSCI Taiwan ETF", [figi.TAIWAN]),
    "EIDO": ("S000028553", "iShares MSCI Indonesia ETF", ["IJ"]),
    "EWA": ("S000004246", "iShares MSCI Australia ETF", ["AT"]),
}

_MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def parse_date(text):
    """'31-MAY-2026' -> '2026-05-31'. Returns None for an empty or unreadable value."""
    try:
        d, m, y = (text or "").strip().split("-")
        return "%04d-%02d-%02d" % (int(y), _MONTHS[m.upper()], int(d))
    except (ValueError, KeyError):
        return None


@contextmanager
def _table(path, name):
    """Open table `name` (without .tsv) from a ZIP file or a folder of extracted files, as text."""
    path = str(path)
    if os.path.isdir(path):
        with open(os.path.join(path, name + ".tsv"), newline="", encoding="utf-8") as f:
            yield f
    else:
        with zipfile.ZipFile(path) as z:
            with z.open(name + ".tsv") as raw:
                yield io.TextIOWrapper(raw, encoding="utf-8", newline="")


def _rows(path, name):
    with _table(path, name) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            yield r


def _num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def read_reports(path, etfs=None):
    """Every equity-holdings report of each fund in the data set, oldest first.

    Returns {etf: [{"as_of", "filed", "accession", "series_name", "rows": [...]}, ...]} for funds found; funds with
    no filing in this data set are left out. A row is {"id", "isin", "cusip", "name", "weight"} where weight is the
    percent of the fund's net assets and id is the ISIN (or CUSIP, or name when neither is filed).
    Only long common-stock positions are kept; cash, derivatives and other lines are dropped. A data set normally
    holds one report per fund; if two reports share a report date, the one with the later filing date is used, so an
    amendment wins.
    """
    wanted = {FUNDS[e][0]: e for e in (etfs or FUNDS)}
    subs = {r["ACCESSION_NUMBER"]: r for r in _rows(path, "SUBMISSION")}
    best = {}  # (etf, report_date) -> (filing_date, accession, series_name)
    for r in _rows(path, "FUND_REPORTED_INFO"):
        etf = wanted.get(r["SERIES_ID"])
        s = subs.get(r["ACCESSION_NUMBER"])
        as_of = parse_date(s["REPORT_DATE"]) if s else None
        if not etf or not as_of:
            continue
        key = (parse_date(s["FILING_DATE"]) or "", r["ACCESSION_NUMBER"])
        if (etf, as_of) not in best or key > best[(etf, as_of)][:2]:
            best[(etf, as_of)] = key + (r["SERIES_NAME"],)
    by_acc = {v[1]: k for k, v in best.items()}
    holdings, hold_ids = {k: [] for k in best}, {}
    for r in _rows(path, "FUND_REPORTED_HOLDING"):
        k = by_acc.get(r["ACCESSION_NUMBER"])
        if k and r["ASSET_CAT"] == "EC" and r["PAYOFF_PROFILE"] == "Long":
            hold_ids[r["HOLDING_ID"]] = r
            holdings[k].append(r)
    isin = {}
    for r in _rows(path, "IDENTIFIERS"):
        if r["HOLDING_ID"] in hold_ids and r["IDENTIFIER_ISIN"]:
            isin.setdefault(r["HOLDING_ID"], r["IDENTIFIER_ISIN"])
    out = {}
    for (etf, as_of), (filed, acc, series_name) in sorted(best.items()):
        merged = {}
        for r in holdings[(etf, as_of)]:
            w = _num(r["PERCENTAGE"])
            if w is None:
                continue
            code = isin.get(r["HOLDING_ID"])
            cusip = r["ISSUER_CUSIP"] if r["ISSUER_CUSIP"] not in ("", "N/A", "000000000") else None
            key = code or cusip or r["ISSUER_NAME"]
            if key in merged:
                merged[key]["weight"] += w
            else:
                merged[key] = {"id": key, "isin": code, "cusip": cusip, "name": r["ISSUER_NAME"], "weight": w}
        rows = sorted(merged.values(), key=lambda x: -x["weight"])
        out.setdefault(etf, []).append(
            {"as_of": as_of, "filed": filed, "accession": acc, "series_name": series_name, "rows": rows})
    return out


def read_holdings(path, etfs=None):
    """The latest report of each fund in the data set: {etf: report} (see read_reports)."""
    return {etf: reports[-1] for etf, reports in read_reports(path, etfs).items()}
