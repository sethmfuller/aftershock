#!/usr/bin/env python3
"""Generate 'why it moved' text for countries, from the evidence only, and cache it in the database.

  python3 scripts/generate_explanations.py --event e1 --country JP --dry-run   # no API call: show the evidence
  python3 scripts/generate_explanations.py --event e1 --country JP KR TW        # calls the API (costs money)
  python3 scripts/generate_explanations.py --all --min-z 2                      # every country with |z| >= 2
  python3 scripts/generate_explanations.py --from-file answers.json              # answers written by hand, no API

Answers file: a JSON list of {"event", "country", "label", "text", "cited_sources"}. Each is checked against
the same evidence and code checks as an API answer and stored under the model name "claude-code-session".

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


MANUAL_MODEL = "claude-code-session"  # text written by Claude Code in a session, not by an API call


def import_answers(path, conn):
    """Check and store hand-written answers. Returns the number rejected."""
    answers = json.loads(Path(path).read_text())
    events = sorted({a["event"] for a in answers})  # only compute the events the file covers
    by_key = {(full["id"], c["code"]): (full, c) for full, c in targets(argparse.Namespace(event=events, country=None, min_z=0.0))}
    rejected = 0
    for a in answers:
        key = (a["event"], a["country"])
        if key not in by_key:
            print("%s %s: unknown event or country, skipped" % key)
            rejected += 1
            continue
        full, c = by_key[key]
        ev = explain.build_evidence(full, c, api._contributors(c["etf"], full["date"]))
        result = {"label": a["label"], "text": a["text"], "cited_sources": a.get("cited_sources", [])}
        problems = explain.validate(result, ev)
        r = {"model": MANUAL_MODEL, "hash": explain.evidence_hash(ev, MANUAL_MODEL), "label": result["label"],
             "text": result["text"], "cited_sources": result["cited_sources"], "problems": problems,
             "status": "rejected" if problems else "ok"}
        db.save_explanation(conn, key[0], key[1], r)
        print("%-8s %-8s %s" % ("%s %s" % key, r["status"], "; ".join(problems)))
        rejected += bool(problems)
    return rejected


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", nargs="*")
    ap.add_argument("--country", nargs="*")
    ap.add_argument("--all", action="store_true", help="required when no --event/--country is given")
    ap.add_argument("--min-z", type=float, default=0.0)
    ap.add_argument("--from-file", help="store hand-written answers from this JSON file (no API call)")
    ap.add_argument("--model", default=explain.DEFAULT_MODEL)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="regenerate even if a current answer exists")
    a = ap.parse_args(argv)
    if a.from_file:
        return 1 if import_answers(a.from_file, db.connect(api._db_path())) else 0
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
