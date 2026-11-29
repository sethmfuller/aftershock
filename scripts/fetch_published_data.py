"""Download the data the live site publishes (the same JSON files scripts/export_static.py writes) into
web/static/data, so the site can be built and tested without database access or secrets.

Used by the pull-request workflow: it must not hold the Firestore credentials. Reads only this
project's own public site.

    python scripts/fetch_published_data.py [--site https://aftershock-8ada2.web.app] [--out web/static/data]
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = "https://aftershock-8ada2.web.app"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aftershock-ci"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", default=SITE)
    ap.add_argument("--out", default="web/static/data")
    a = ap.parse_args()
    site, out = a.site.rstrip("/"), Path(a.out)

    jobs: list[tuple[str, Path]] = []
    events_raw = get(f"{site}/data/events.json")
    events = json.loads(events_raw)
    (out / "events").mkdir(parents=True, exist_ok=True)
    (out / "events.json").write_bytes(events_raw)

    for ev in events:
        raw = get(f"{site}/data/events/{ev['id']}.json")
        (out / "events" / f"{ev['id']}.json").write_bytes(raw)
        (out / "events" / ev["id"]).mkdir(exist_ok=True)
        for c in json.loads(raw)["countries"]:
            jobs.append((f"{site}/data/events/{ev['id']}/{c['code']}.json", out / "events" / ev["id"] / f"{c['code']}.json"))

    def fetch(job: tuple[str, Path]) -> None:
        url, path = job
        path.write_bytes(get(url))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(fetch, jobs))
    print(f"Wrote {len(events)} events and {len(jobs)} country files to {out}")


if __name__ == "__main__":
    main()
