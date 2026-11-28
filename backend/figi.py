"""Turn an ISIN into a Yahoo price symbol using OpenFIGI's free mapping API.

https://www.openfigi.com/api/documentation : POST https://api.openfigi.com/v3/mapping with a list of
{"idType": "ID_ISIN", "idValue": ...}. No key is needed (25 requests a minute, 10 ISINs per request).
The terms (https://www.openfigi.com/docs/terms-of-service) dedicate FIGI identifiers to the public domain;
the descriptive fields (ticker, name) are not clearly covered, so they are used only to build the price
symbol and are not displayed anywhere.

One ISIN has many listings (often over a hundred). We take the listing on the fund's home exchange; if there is
none, the holding gets no symbol. Nothing is guessed.
"""
import json
import time
import urllib.error
import urllib.request

URL = "https://api.openfigi.com/v3/mapping"
BATCH = 10          # jobs per request without an API key
PAUSE = 2.6         # seconds between requests: stays under 25 requests a minute

TAIWAN = "TT (Taiwan Stock Exchange)"   # OpenFIGI really returns this long string for the Taiwan exchange

# OpenFIGI exchange code -> Yahoo symbol suffix ("" for US listings).
YAHOO_SUFFIX = {
    "US": "", "CT": ".TO", "MM": ".MX", "BZ": ".SA", "LN": ".L", "FP": ".PA", "SM": ".MC", "NA": ".AS",
    "GY": ".DE", "SW": ".SW", "IM": ".MI", "SS": ".ST", "TI": ".IS", "IT": ".TA", "AB": ".SR", "SJ": ".JO",
    "IN": ".NS", "HK": ".HK", "KS": ".KS", "KQ": ".KQ", "JT": ".T", TAIWAN: ".TW", "IJ": ".JK", "AT": ".AX",
}


def yahoo_symbol(ticker, exch_code):
    """Yahoo symbol for a FIGI ticker on an exchange, or None if the exchange is not in the table."""
    suffix = YAHOO_SUFFIX.get(exch_code)
    if suffix is None or not ticker:
        return None
    t = ticker.strip().rstrip("/*").replace("/", "-").replace(" ", "-")  # Mexican tickers end in "*"
    if suffix == ".HK" and t.isdigit():
        t = t.zfill(4)
    return t + suffix


def alternatives(symbol):
    """Other spellings of a Yahoo symbol to try if `symbol` has no prices, never used without checking prices.

    Swedish share classes: Bloomberg-style VOLVB is VOLV-B on Yahoo.
    """
    base, dot, suffix = symbol.rpartition(".")
    if dot and suffix == "ST" and "-" not in base and len(base) > 2 and base[-1] in "ABCD":
        return [base[:-1] + "-" + base[-1] + ".ST"]
    return []


def pick_listing(data, exch_codes):
    """A listing on one of the home exchanges, in order of preference; else None.

    Common stock on any home exchange beats a preference share (Brazil's large banks and Petrobras are
    only available as preference shares, which is what the fund holds).
    """
    for kind in ("Common Stock", "Preference"):
        for code in exch_codes:
            for item in data or []:
                if item.get("exchCode") == code and item.get("ticker") and \
                   item.get("securityType") == kind and item.get("marketSector") == "Equity":
                    return item
    return None


def _post(jobs, api_key=None, tries=4):
    headers = {"Content-Type": "application/json", "User-Agent": "aftershock-client"}
    if api_key:
        headers["X-OPENFIGI-APIKEY"] = api_key
    req = urllib.request.Request(URL, data=json.dumps(jobs).encode(), headers=headers)
    for attempt in range(tries):
        try:
            return json.load(urllib.request.urlopen(req, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < tries - 1:
                time.sleep(float(e.headers.get("retry-after") or 30))
                continue
            raise
    raise RuntimeError("OpenFIGI: too many retries")


def map_isins(requests, post=_post, pause=PAUSE, out=print):
    """requests: list of (isin, exchange codes). Returns {isin: (yahoo_symbol, exch_code)} for those that map.

    ISINs are sent once each, 10 at a time. `post` is injectable for tests.
    """
    uniq = {}
    for isin, codes in requests:
        uniq.setdefault(isin, codes)
    items = list(uniq.items())
    result = {}
    for i in range(0, len(items), BATCH):
        chunk = items[i:i + BATCH]
        resp = post([{"idType": "ID_ISIN", "idValue": isin} for isin, _ in chunk])
        for (isin, codes), r in zip(chunk, resp):
            item = pick_listing(r.get("data"), codes)
            sym = yahoo_symbol(item["ticker"], item["exchCode"]) if item else None
            if sym:
                result[isin] = (sym, item["exchCode"])
        out("  mapped %d of %d ISINs so far" % (len(result), min(i + BATCH, len(items))))
        if i + BATCH < len(items):
            time.sleep(pause)
    return result
