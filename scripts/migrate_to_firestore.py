#!/usr/bin/env python3
"""Copy the local SQLite database into Firestore (one time, or to re-sync).

    python3 scripts/migrate_to_firestore.py firestore://PROJECT_ID [--source data/aftershock.db] [--dry-run]

Copies prices (adj_close only), every holdings report of every fund, and explanations. The fetch log is not copied. Uses your
application-default credentials (see docs/RUNNING.md). Re-running overwrites documents with the
local data, so run it only while the local file is the newer copy.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402


def migrate(source, dest, out=print):
    """Copy everything from store `source` to store `dest`; returns counts."""
    counts = {"symbols": 0, "price_rows": 0, "holdings_funds": 0, "holdings_reports": 0, "holdings_rows": 0, "explanations": 0}
    for sym in source.symbols():
        pts = source.closes(sym)
        dest.upsert_prices(sym, [{"date": d, "adj_close": v} for d, v in pts])
        counts["symbols"] += 1
        counts["price_rows"] += len(pts)
        out("prices   %-8s %5d rows" % (sym, len(pts)))
    for etf in source.holdings_etfs():
        reports = source.holdings_reports(etf)
        for as_of, rows in reports.items():
            dest.save_holdings(etf, as_of, rows)
            counts["holdings_reports"] += 1
            counts["holdings_rows"] += len(rows)
        counts["holdings_funds"] += 1
        out("holdings %-8s %3d reports" % (etf, len(reports)))
    for row in source.all_explanations():
        dest.save_explanation(row["event_id"], row["country"], {
            "hash": row["input_hash"], "model": row["model"], "status": row["status"], "label": row["label"],
            "text": row["text"], "created_at": row["created_at"],
            "cited_sources": json.loads(row["cited_sources"] or "[]"),
            "problems": json.loads(row["problems"] or "[]")})
        counts["explanations"] += 1
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dest", help="firestore://PROJECT_ID")
    ap.add_argument("--source", default=str(db.DEFAULT_DB), help="SQLite file to copy from")
    ap.add_argument("--dry-run", action="store_true", help="count what would be copied; write nothing")
    args = ap.parse_args(argv)
    if not args.dest.startswith(db.FIRESTORE_PREFIX):
        ap.error("dest must start with " + db.FIRESTORE_PREFIX)
    source = db.connect(args.source)
    if args.dry_run:
        syms = source.symbols()
        print("Would copy %d symbols (%d price rows), %d funds with holdings, %d explanations" % (
            len(syms), sum(len(source.closes(s)) for s in syms), len(source.holdings_etfs()), len(source.all_explanations())))
        return 0
    counts = migrate(source, db.connect(args.dest))
    print("Copied: %s" % counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
