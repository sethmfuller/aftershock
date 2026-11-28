#!/usr/bin/env python3
"""Load an ETF holdings CSV (the fund provider's own download) into the database.

Usage:
  python3 scripts/import_holdings.py EWJ path/to/EWJ_holdings.csv --source "iShares EWJ holdings download"
Then fetch company prices for the top holdings:
  python3 scripts/import_holdings.py EWJ --fetch-prices --top 10
"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db, holdings  # noqa: E402
from backend.providers import ProviderError, YahooChartProvider  # noqa: E402
import time  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("etf")
    ap.add_argument("csv", nargs="?")
    ap.add_argument("--source", default="holdings file (unspecified)")
    ap.add_argument("--fetch-prices", action="store_true")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--db", default=db.default_target(), help="SQLite path or firestore://PROJECT_ID (default: $AFTERSHOCK_DB or data/aftershock.db)")
    a = ap.parse_args(argv)
    conn = db.connect(a.db)
    if a.csv:
        text = Path(a.csv).read_text(encoding="utf-8-sig", errors="replace")
        rows, as_of, skipped = holdings.parse_holdings_csv(text, a.source)
        n = db.replace_holdings(conn, a.etf, rows)
        print("%s: %d holdings stored (as of %s)" % (a.etf, n, as_of or "unknown"))
        if skipped:
            print("  no Yahoo symbol for %d rows (unknown exchange), e.g. %s" % (len(skipped), ", ".join(skipped[:5])))
    if a.fetch_prices:
        prov = YahooChartProvider()
        top = [h for h in db.holdings(conn, a.etf, a.top * 3) if h["yahoo_symbol"]][: a.top]
        for h in top:
            try:
                saved = db.upsert_prices(conn, h["yahoo_symbol"], prov.fetch_daily(h["yahoo_symbol"], date.fromisoformat(a.start), date.today()))
                print("  %-10s %5d rows" % (h["yahoo_symbol"], saved))
            except ProviderError as e:
                print("  %-10s FAILED: %s" % (h["yahoo_symbol"], e))
            time.sleep(0.6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
