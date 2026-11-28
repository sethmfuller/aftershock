"""Write the API's responses as static JSON files for the public site (no server needed).

    python3 scripts/export_static.py [--no-holdings] [--out web/static/data] [--db data/aftershock.db]

Files, with the same shapes the API returns:
    events.json                  GET /api/events
    events/{id}.json             GET /api/events/{id}
    events/{id}/{CODE}.json      GET /api/events/{id}/countries/{CODE}

Needs the API's packages (fastapi), since it reuses backend/api.py's calculations.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))


def export(out, holdings=True):
    """Write all files under `out`; returns (events, country files)."""
    from backend import api

    # Remove only what this script writes, so a mistaken --out cannot delete anything else.
    (out / "events.json").unlink(missing_ok=True)
    shutil.rmtree(out / "events", ignore_errors=True)

    events = api.list_events()
    write_json(out / "events.json", events)
    n_countries = 0
    for ev in events:
        detail = api.get_event(ev["id"])
        write_json(out / "events" / (ev["id"] + ".json"), detail)
        for c in detail["countries"]:
            write_json(out / "events" / ev["id"] / (c["code"] + ".json"),
                       api.reaction_payload(ev["id"], c["code"], holdings=holdings))
            n_countries += 1
    return len(events), n_countries


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "web" / "static" / "data"))
    ap.add_argument("--db", help="SQLite file (default: data/aftershock.db)")
    ap.add_argument("--no-holdings", action="store_true",
                    help="leave out company contributors, and explanations written from them")
    args = ap.parse_args()
    if args.db:
        os.environ["AFTERSHOCK_DB"] = args.db
    n_events, n_countries = export(Path(args.out), holdings=not args.no_holdings)
    print("Wrote %d events and %d country files to %s%s" % (
        n_events, n_countries, args.out, " (no holdings)" if args.no_holdings else ""))


if __name__ == "__main__":
    main()
