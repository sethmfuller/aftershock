"""ETF holdings: parse a published holdings CSV and work out each company's contribution.

Holdings files come from the fund provider's own download (for example the "Download
holdings" CSV on an iShares fund page). Nothing here scrapes anything: you save the file,
scripts/import_holdings.py loads it.

Caveats the UI must state: weights are as of the filing or file date, not the event date; company
moves are in local currency while the ETF is in US dollars, so contributions are approximate.
"""
import csv
import io
import re
from datetime import date
import xml.etree.ElementTree as ET

from . import metrics

# Exchange name (as iShares writes it) -> Yahoo symbol suffix. "" means a US listing.
EXCHANGE_SUFFIX = {
    "new york stock exchange inc.": "", "nyse mkt llc": "", "nasdaq": "", "nyse": "",
    "tokyo stock exchange": ".T", "london stock exchange": ".L", "xetra": ".DE",
    "nyse euronext - euronext paris": ".PA", "euronext paris": ".PA",
    "euronext amsterdam": ".AS", "nyse euronext - euronext amsterdam": ".AS",
    "bolsa de madrid": ".MC", "bolsa de madrid (spanish stock exchange)": ".MC",
    "borsa italiana": ".MI", "six swiss exchange": ".SW", "nasdaq omx nordic": ".ST",
    "nasdaq omx nordic exchange": ".ST", "toronto stock exchange": ".TO", "tsx": ".TO",
    "bolsa de valores de sao paulo": ".SA", "bm&f bovespa": ".SA", "b3 sa": ".SA",
    "bolsa mexicana de valores": ".MX", "korea exchange (stock market)": ".KS",
    "taiwan stock exchange": ".TW", "gretai securities market": ".TWO",
    "korea exchange (kosdaq)": ".KQ", "hong kong exchanges and clearing ltd": ".HK",
    "national stock exchange of india": ".NS", "bse ltd": ".BO",
    "asx - all markets": ".AX", "australian securities exchange": ".AX",
    "johannesburg stock exchange": ".JO", "saudi stock exchange": ".SR",
    "tel aviv stock exchange": ".TA", "borsa istanbul": ".IS", "indonesia stock exchange": ".JK",
    "shanghai stock exchange": ".SS", "shenzhen stock exchange": ".SZ",
}


def yahoo_symbol(ticker, exchange):
    """Best-effort Yahoo symbol, or None if the exchange is unknown (those rows are skipped)."""
    suffix = EXCHANGE_SUFFIX.get((exchange or "").strip().lower())
    if suffix is None:
        return None
    t = ticker.strip().rstrip("/").replace("/", "-").replace(" ", "-")
    if suffix == ".HK" and t.isdigit():
        t = t.zfill(4)
    return t + suffix


_SS = "{urn:schemas-microsoft-com:office:spreadsheet}"


def spreadsheetml_to_csv(text, sheet="Holdings"):
    """Turn the 'Holdings' sheet of an iShares .xls (SpreadsheetML XML) into CSV text.

    These files contain unescaped '&' in link URLs, so those are escaped before parsing.
    """
    text = re.sub(r"&(?!(amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", text)
    root = ET.fromstring(text.encode("utf-8"))
    for ws in root.iter(_SS + "Worksheet"):
        if ws.get(_SS + "Name") != sheet:
            continue
        out = io.StringIO()
        w = csv.writer(out)
        for row in ws.iter(_SS + "Row"):
            cells = []
            for c in row.findall(_SS + "Cell"):
                d = c.find(_SS + "Data")
                cells.append((d.text or "") if d is not None else "")
            w.writerow(cells)
        return out.getvalue()
    raise ValueError("no '%s' sheet in this file" % sheet)


def parse_holdings_csv(text, source):
    """Parse a holdings CSV. Finds the header row containing Ticker and Weight columns.

    Returns (rows, as_of, skipped) where skipped lists tickers with no usable exchange.
    Accepts iShares files (preamble lines, 'Weight (%)') and plain ticker,name,weight[,exchange,yahoo_symbol].
    """
    text = text.lstrip("\ufeff")
    if text.lstrip().startswith("<?xml"):
        text = spreadsheetml_to_csv(text)
    lines = text.splitlines()
    as_of = None
    for ln in lines[:12]:
        m = re.search(r"as of[\",\s]+([A-Za-z]{3} \d{1,2}, \d{4}|\d{4}-\d{2}-\d{2})", ln, re.I)
        if m:
            as_of = m.group(1)
            break
    start = next((i for i, ln in enumerate(lines)
                  if re.search(r"(^|,)\"?ticker\"?(,|$)", ln, re.I) and "weight" in ln.lower()), None)
    if start is None:
        raise ValueError("no header row with Ticker and Weight columns")
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    cols = {k.strip().lower(): k for k in reader.fieldnames or []}
    wkey = next((k for low, k in cols.items() if low.startswith("weight")), None) \
        or next((k for low, k in cols.items() if low in ("market weight", "notional weight")), None)
    if wkey is None:
        raise ValueError("no weight column (expected 'Weight (%)' or 'Market Weight')")
    rows, skipped = [], []
    for r in reader:
        ticker = (r.get(cols["ticker"]) or "").strip()
        if not ticker or ticker == "-":
            continue
        try:
            weight = float((r.get(wkey) or "").replace(",", "").replace("%", ""))
        except ValueError:
            continue
        asset = (r.get(cols.get("asset class", ""), "") or "Equity").strip().lower()
        if asset not in ("equity", ""):
            continue  # skip cash, futures and money-market lines
        exch = (r.get(cols["exchange"]) or "").strip() if "exchange" in cols else ""
        ysym = (r.get(cols["yahoo_symbol"]) or "").strip() if "yahoo_symbol" in cols else ""
        ysym = ysym or yahoo_symbol(ticker, exch)
        if not ysym:
            skipped.append(ticker)
        rows.append({"ticker": ticker, "name": (r.get(cols.get("name", ""), "") or ticker).strip(),
                     "weight": weight, "exchange": exch or None, "yahoo_symbol": ysym or None,
                     "as_of": as_of, "source": source})
    return rows, as_of, skipped


def pick_report(dates, event_date):
    """Which stored report's weights to use for an event: (as_of, gap_days).

    dates: report dates ('YYYY-MM-DD', or '' when unknown), any order. Uses the latest report dated on or
    before the event, so the weights are what the fund held before the event moved prices; gap_days is how
    many days before the event that report is (>= 0). If every report is dated after the event, uses the
    earliest one and gap_days is negative (days after the event). A report of unknown date is used only
    when it is the only one (gap_days None). Returns (None, None) when there are no reports.
    """
    known = sorted(d for d in dates if d)
    if not known:
        return ("", None) if dates else (None, None)
    before = [d for d in known if d <= event_date]
    as_of = before[-1] if before else known[0]
    gap = (date.fromisoformat(event_date) - date.fromisoformat(as_of)).days
    return as_of, gap


def gap_text(days):
    """'12 days', '3 months' or '2.5 years' for a gap in days (always positive)."""
    days = abs(days)
    if days < 60:
        return "%d day%s" % (days, "" if days == 1 else "s")
    months = round(days / 30.44)
    if months < 24:
        return "%d months" % months
    return "%.1f years" % (days / 365.25)


def contributors(holdings, series_by_symbol, etf_series, event_date, window, top=5):
    """Rank holdings by contribution = weight x company move, over one window.

    holdings: dicts with ticker, name, weight (percent), yahoo_symbol.
    window: index into metrics.WINDOW_OFFSETS.
    contribution is in percentage points of the ETF's move: weight% x move% / 100.
    Holdings without price history are left out (never guessed).
    A company's move covers the same dates as the fund's window (`etf_series` sets them); a company that
    did not trade on the last date of a short window (event day, +1 day), for example on a local holiday, is left
    out of that window; for the week and month windows it may use its last close up to 5 days earlier.
    """
    base_date, end_dates = metrics.window_dates(etf_series, event_date)
    end_date = end_dates[window]
    long_window = metrics.WINDOW_OFFSETS[window] >= metrics.LONG_WINDOW_OFFSET
    slack = metrics.LONG_WINDOW_END_SLACK_DAYS if long_window else 0
    items = []
    for h in holdings:
        series = series_by_symbol.get(h.get("yahoo_symbol") or "")
        if not series:
            continue
        move = metrics.move_between(series, base_date, end_date, slack)
        if move is None:
            continue
        items.append({"ticker": h["ticker"], "name": h["name"], "weight": h["weight"],
                      "move": move, "contribution": h["weight"] * move / 100.0})
    items.sort(key=lambda i: abs(i["contribution"]), reverse=True)
    return items[:top]
