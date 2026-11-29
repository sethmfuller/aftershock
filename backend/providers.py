"""Price providers. Each exposes name and fetch_daily(symbol, start, end) -> list of row dicts.

YahooChartProvider uses Yahoo's unofficial chart endpoint. It is undocumented,
has no SLA, and its terms may not allow republishing the data. That is fine for
personal development; swap in a licensed provider before launching publicly.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone


class ProviderError(Exception):
    pass


def _to_epoch(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


class YahooChartProvider:
    name = "yahoo_chart"
    BASE = "https://query1.finance.yahoo.com/v8/finance/chart/"
    HEADERS = {"User-Agent": "Mozilla/5.0 (aftershock dev script)", "Accept": "application/json"}

    def __init__(self, timeout=20, retries=3, backoff=2.0):
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff

    def fetch_daily(self, symbol, start: date, end: date):
        qs = urllib.parse.urlencode({
            "period1": _to_epoch(start),
            "period2": _to_epoch(end + timedelta(days=1)),
            "interval": "1d",
            "events": "div,splits",
        })
        url = self.BASE + urllib.parse.quote(symbol) + "?" + qs
        last_err = None
        for attempt in range(1, self.retries + 1):
            try:
                req = urllib.request.Request(url, headers=self.HEADERS)
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                return self.parse(payload)
            except urllib.error.HTTPError as e:
                last_err = e
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                last_err = e
            time.sleep(self.backoff * attempt)
        raise ProviderError("%s: %s" % (symbol, last_err))

    @staticmethod
    def parse(payload):
        chart = payload.get("chart") or {}
        if chart.get("error"):
            raise ProviderError(str(chart["error"]))
        results = chart.get("result") or []
        if not results:
            return []
        r = results[0]
        stamps = r.get("timestamp") or []
        quote = (r.get("indicators", {}).get("quote") or [{}])[0]
        adj = (r.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
        meta = r.get("meta") or {}
        offset = meta.get("gmtoffset", 0) or 0
        is_currency = meta.get("instrumentType") == "CURRENCY"
        if is_currency:
            # Currency bars start at midnight London time, stamped in UTC (23:00 the day before in summer) with
            # a reported offset of 0, so the stamp's date can be a day early. Two hours puts both seasons on
            # the bar's own day.
            offset = 2 * 3600
        rows = []
        for i, ts in enumerate(stamps):
            close = _at(quote.get("close"), i)
            if close is None:
                continue  # non-trading rows come back as nulls
            when = datetime.fromtimestamp(ts + offset, tz=timezone.utc).date()
            if is_currency and when.weekday() >= 5:
                continue  # the newest row can be a live weekend quote, not a daily close
            day = when.isoformat()
            rows.append({
                "date": day,
                "open": _at(quote.get("open"), i),
                "high": _at(quote.get("high"), i),
                "low": _at(quote.get("low"), i),
                "close": close,
                "adj_close": _at(adj, i) if adj else close,
                "volume": _at(quote.get("volume"), i),
            })
        return rows


def _at(seq, i):
    if not seq or i >= len(seq):
        return None
    return seq[i]
