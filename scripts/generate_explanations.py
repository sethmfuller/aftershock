#!/usr/bin/env python3
"""Generate 'why it moved' text for countries, from the evidence only, and cache it in the database.

  python3 scripts/generate_explanations.py --event e1 --country JP --dry-run   # no API call: show the evidence
  python3 scripts/generate_explanations.py --event e1 --country JP KR TW        # calls the API (costs money)
  python3 scripts/generate_explanations.py --all --min-z 2                      # every country with |z| >= 2

Needs ANTHROPIC_API_KEY in your shell (never put it in a file in this repo). Restart the API after.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import api, db, explain  # noqa: E402
from backend.events import EVENTS  # noqa: E402


def targets(args):
    for ev in EVENTS:
        if args.event and ev["id"] not in args.event:
            continue
        full = api._compute(ev["id"])
        for c in full["countries"]:
            if args.country and c["code"] not in args.country:
                continue
            z = c["z"][explain.WINDOW]
            if args.min_z and (z is None or abs(z) < args.min_z):
                continue
            yield full, c


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", nargs="*")
    ap.add_argument("--country", nargs="*")
    ap.add_argument("--all", action="store_true", help="required when no --event/--country is given")
    ap.add_argument("--min-z", type=float, default=0.0)
    ap.add_argument("--model", default=explain.DEFAULT_MODEL)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="regenerate even if a current answer exists")
    a = ap.parse_args(argv)
    if not (a.event or a.country or a.all):
        ap.error("give --event/--country, or --all")
    jobs = list(targets(a))
    print("%d explanation(s) selected" % len(jobs))
    client = None
    conn = db.connect(api._db_path())
    for full, c in jobs:
        contrib = api._contributors(c["etf"], full["date"])
        ev = explain.build_evidence(full, c, contrib)
        label = "%s %s" % (full["id"], c["code"])
        if a.dry_run:
            print("\n== %s ==\n%s" % (label, json.dumps(ev, indent=1)))
            continue
        row = db.get_explanation(conn, full["id"], c["code"])
        if row and row["status"] == "ok" and row["input_hash"] == explain.evidence_hash(ev, a.model) and not a.force:
            print("%-8s up to date, skipped" % label)
            continue
        if client is None:
            import anthropic
            client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        r = explain.explain(client, full, c, contrib, a.model)
        db.save_explanation(conn, full["id"], c["code"], r)
        print("%-8s %-8s %s" % (label, r["status"], r["label"] or "; ".join(r["problems"])))
        if r["status"] == "ok":
            print("         " + r["text"])
        else:
            print("         rejected: " + "; ".join(r["problems"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
