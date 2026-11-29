#!/usr/bin/env python3
"""Download daily price history for the tracked ETFs into SQLite.

Usage:
  python3 scripts/fetch_history.py                  # all 23 ETFs and the 17 currency pairs, from 2019-01-01
  python3 scripts/fetch_history.py --symbols EWJ SPY
  python3 scripts/fetch_history.py --start 2015-01-01 --full   # ignore what is stored
  python3 scripts/fetch_history.py --with-holdings  # also refresh the companies in each fund's latest holdings report
Re-running is safe: it only fetches what is new (with a few days of overlap
to pick up corrections) and upserts rows.
"""
import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.providers import YahooChartProvider, ProviderError  # noqa: E402
from backend.symbols import ALL_ETFS, CURRENCY_SYMBOLS  # noqa: E402
import time  # noqa: E402


def run(symbols, start, end, db_path, provider, full=False, pause=0.6, out=print):
    conn = db.connect(db_path)
    failures = []
    for n, sym in enumerate(symbols, 1):
        begin = start
        if not full:
            last = db.last_date(conn, sym)
            if last:
                begin = max(start, date.fromisoformat(last) - timedelta(days=5))
        try:
            rows = provider.fetch_daily(sym, begin, end)
            saved = db.upsert_prices(conn, sym, rows)
            db.log_fetch(conn, sym, provider.name, saved, "ok")
            out("[%2d/%d] %-5s %5d rows  (%s to %s)" % (
                n, len(symbols), sym, saved,
                rows[0]["date"] if rows else "-", rows[-1]["date"] if rows else "-"))
        except ProviderError as e:
            failures.append(sym)
            db.log_fetch(conn, sym, provider.name, 0, "error", str(e))
            out("[%2d/%d] %-5s FAILED: %s" % (n, len(symbols), sym, e))
        if n < len(symbols):
            time.sleep(pause)
    conn.close()
    return failures


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbols", nargs="*", default=ALL_ETFS + CURRENCY_SYMBOLS)
    ap.add_argument("--start", default="2019-01-01", help="YYYY-MM-DD (default covers the 2020 events plus a volatility lookback)")
    ap.add_argument("--end", default=None, help="YYYY-MM-DD (default today)")
    ap.add_argument("--db", default=db.default_target(), help="SQLite path or firestore://PROJECT_ID (default: $AFTERSHOCK_DB or data/aftershock.db)")
    ap.add_argument("--full", action="store_true", help="refetch the whole range")
    ap.add_argument("--with-holdings", action="store_true",
                    help="also refresh the company stocks in each fund's latest holdings report (older reports' "
                         "companies keep the history already stored)")
    args = ap.parse_args(argv)
    end = date.fromisoformat(args.end) if args.end else date.today()
    symbols = list(args.symbols)
    if args.with_holdings:
        conn = db.connect(args.db)
        for etf in conn.holdings_etfs():
            symbols += sorted({h["yahoo_symbol"] for h in conn.holdings(etf) if h["yahoo_symbol"]} - set(symbols))
        conn.close()
    failures = run(symbols, date.fromisoformat(args.start), end, args.db, YahooChartProvider(), full=args.full)
    if failures:
        print("\nFailed symbols: " + " ".join(failures))
        return 1
    print("\nDone. Database: " + args.db)
    return 0


if __name__ == "__main__":
    sys.exit(main())
