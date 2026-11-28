#!/usr/bin/env python3
"""Print the computed reaction table for each curated event, from the local database.

Run after fetch_history.py to sanity-check the numbers against what you know happened.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db, metrics  # noqa: E402
from backend.events import EVENTS  # noqa: E402
from backend.symbols import COUNTRIES  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=db.default_target(), help="SQLite path or firestore://PROJECT_ID (default: $AFTERSHOCK_DB or data/aftershock.db)")
    args = ap.parse_args(argv)
    conn = db.connect(args.db)
    series = {code: db.closes(conn, etf) for code, _, etf in COUNTRIES}
    for ev in EVENTS:
        rows = []
        for code, name, etf in COUNTRIES:
            if not series[code]:
                continue
            r = metrics.country_reaction(series[code], ev["date"])
            rows.append((code, r))
        mag = metrics.event_magnitude([r["z"][0] for _, r in rows])
        print("\n%s  %s" % (ev["date"], ev["title"]))
        print("  magnitude: %s (%s)" % ("n/a" if mag is None else "%.1f" % mag, metrics.magnitude_label(mag)))
        print("  %-3s %9s %9s %9s %9s %8s" % (("",) + metrics.WINDOW_LABELS + ("vol%",)))
        for code, r in sorted(rows, key=lambda x: (x[1]["z"][0] is None, x[1]["z"][0] or 0)):
            cells = ["%+.1f%%" % m if m is not None else "n/a" for m in r["moves"]]
            z0 = "%+.1fx" % r["z"][0] if r["z"][0] is not None else "n/a"
            vol = "%.2f" % r["vol"] if r["vol"] else "n/a"
            print("  %-3s %9s %9s %9s %9s %8s  (event day %s normal)" % ((code,) + tuple(cells) + (vol, z0)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
