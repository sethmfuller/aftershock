#!/usr/bin/env python3
"""Load fund holdings from an SEC Form N-PORT data set (a ZIP or the folder it was extracted into).

Download the quarterly ZIP in a browser from
https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets (the SEC blocks scripted downloads).

Usage:
  python3 scripts/import_nport.py ~/Downloads/2026q3_nport.zip                  # all 23 funds, map the top 10 holdings
  python3 scripts/import_nport.py ~/Downloads/20*_nport.zip --fetch-prices      # several quarters at once, plus company prices
  python3 scripts/import_nport.py DATASET --etf EWJ EWY --top 15
  python3 scripts/import_nport.py DATASET --dry-run                              # read and map, write nothing

Every report in the data sets is stored, one set of holdings per fund and report date, so an event can use the weights
the fund held when it happened. Re-importing a data set replaces the same report dates and keeps the others. If two
data sets hold a report for the same fund and date, the one filed later (an amendment) is kept. Only the top N holdings
of each report by weight get a Yahoo symbol (through OpenFIGI, backend/figi.py); the rest are stored with their weight
and no symbol. The 'ticker' column holds the ISIN (N-PORT's own identifier), and 'exchange' holds the OpenFIGI exchange
code that was matched.
"""
import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db, figi, nport  # noqa: E402
from backend.providers import ProviderError, YahooChartProvider  # noqa: E402


def source_text(etf, fund):
    name = nport.FUNDS[etf][1]
    return "SEC Form N-PORT, %s, filed %s (accession %s)" % (name, fund["filed"], fund["accession"])


def build_rows(etf, fund, mapping, top):
    """Stored rows for one fund: top N get the symbol found in `mapping` ({isin: (symbol, exchange)})."""
    rows = []
    for n, h in enumerate(fund["rows"]):
        sym, exch = (mapping.get(h["isin"]) or (None, None)) if n < top and h["isin"] else (None, None)
        rows.append({"ticker": h["id"], "name": h["name"], "weight": h["weight"], "exchange": exch,
                     "yahoo_symbol": sym, "as_of": fund["as_of"], "source": source_text(etf, fund)})
    return rows


def fetch_company_prices(conn, symbols, provider, out=print, pause=0.6):
    """Fetch daily prices for each symbol, trying figi.alternatives() when one has none.

    Returns {symbol: the symbol that has prices, or None}. Existing history is extended, not refetched.
    """
    resolved = {}
    for n, sym in enumerate(sorted(symbols), 1):
        resolved[sym] = None
        for candidate in [sym] + figi.alternatives(sym):
            try:
                begin = date(2019, 1, 1)
                last = db.last_date(conn, candidate)
                if last:
                    begin = max(begin, date.fromisoformat(last))
                saved = db.upsert_prices(conn, candidate, provider.fetch_daily(candidate, begin, date.today()))
                if saved or db.last_date(conn, candidate):
                    resolved[sym] = candidate
                    out("  [%3d/%d] %-12s %5d rows%s" % (n, len(symbols), candidate, saved, "" if candidate == sym else "  (instead of %s)" % sym))
                    break
            except ProviderError as e:
                out("  [%3d/%d] %-12s FAILED: %s" % (n, len(symbols), candidate, e))
            time.sleep(pause)
        time.sleep(pause)
    return resolved


def collect(paths, etfs, out=print):
    """Read the data sets; returns {etf: {as_of: report}} (see nport.read_reports), later filings winning."""
    reports = {}
    for path in paths:
        out("Reading %s ..." % path)
        found = nport.read_reports(path, etfs)
        for etf, items in found.items():
            for rep in items:
                kept = reports.setdefault(etf, {}).get(rep["as_of"])
                if kept is None or rep["filed"] >= kept["filed"]:
                    reports[etf][rep["as_of"]] = rep
        missing = [e for e in etfs if e not in found]
        out("  %d reports for %d funds%s" % (
            sum(len(v) for v in found.values()), len(found),
            "; no filing for " + " ".join(missing) if missing else ""))
    return reports


def run(paths, etfs, top, db_target, post=figi._post, fetch_prices=None, dry_run=False, out=print):
    """Store every report in the data sets. Returns {etf: number of reports stored}.

    paths: data set ZIPs or folders (a single path is accepted). fetch_prices: a provider with fetch_daily, or None.
    With fetch_prices, a symbol that has no price history is not stored as the holding's symbol, so the
    stored symbols are only ones with data.
    """
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    reports = collect(paths, etfs, out)
    requests = [(h["isin"], nport.FUNDS[e][2]) for e, by_date in reports.items()
                for rep in by_date.values() for h in rep["rows"][:top] if h["isin"]]
    out("Mapping %d ISINs through OpenFIGI..." % len({r[0] for r in requests}))
    mapping = figi.map_isins(requests, post=post, out=out)
    conn = None if dry_run else db.connect(db_target)
    if conn and fetch_prices:
        resolved = fetch_company_prices(conn, {sym for sym, _ in mapping.values()}, fetch_prices, out=out)
        mapping = {isin: (resolved[sym], exch) for isin, (sym, exch) in mapping.items() if resolved.get(sym)}
    stored = {}
    for etf, by_date in sorted(reports.items()):
        for as_of in sorted(by_date):
            fund = by_date[as_of]
            rows = build_rows(etf, fund, mapping, top)
            mapped = sum(1 for r in rows if r["yahoo_symbol"])
            covered = sum(r["weight"] for r in rows if r["yahoo_symbol"])
            out("%-5s as of %s: %3d equities, %5.1f%% of fund; %d of top %d %s (%.1f%% of fund)" % (
                etf, as_of, len(rows), sum(r["weight"] for r in rows), mapped, top,
                "have prices" if fetch_prices else "mapped", covered))
            if as_of == max(by_date):  # list the gaps for each fund's newest report only
                for r in rows[:top]:
                    if not r["yahoo_symbol"]:
                        out("        no symbol: %-12s %s (%.2f%%)" % (r["ticker"], r["name"][:34], r["weight"]))
            if conn:
                db.save_holdings(conn, etf, as_of, rows)
                stored[etf] = stored.get(etf, 0) + 1
    return stored


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset", nargs="+", help="one or more N-PORT ZIPs, or folders they were extracted into")
    ap.add_argument("--etf", nargs="*", default=list(nport.FUNDS), help="ETFs to load (default: all)")
    ap.add_argument("--top", type=int, default=10, help="how many of the largest holdings get a price symbol")
    ap.add_argument("--fetch-prices", action="store_true", help="also fetch daily prices for the mapped companies")
    ap.add_argument("--dry-run", action="store_true", help="read and map; write nothing")
    ap.add_argument("--db", default=db.default_target(), help="SQLite path or firestore://PROJECT_ID (default: $AFTERSHOCK_DB or data/aftershock.db)")
    a = ap.parse_args(argv)
    unknown = [e for e in a.etf if e not in nport.FUNDS]
    if unknown:
        ap.error("unknown ETF(s): " + " ".join(unknown))
    run(sorted(a.dataset), a.etf, a.top, a.db, fetch_prices=YahooChartProvider() if a.fetch_prices else None, dry_run=a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
