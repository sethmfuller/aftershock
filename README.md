# Aftershock

See AFTERSHOCK_BRIEF.md for the product and plan, and aftershock-mock.dc.html for the visual reference.

## Step 1: price history (this is done, run it on your Mac)

    python3 scripts/fetch_history.py        # downloads daily history for the 23 ETFs into data/aftershock.db
    python3 scripts/check_events.py         # prints the computed reaction table for each curated event
    python3 -m unittest discover -s tests   # offline tests, no network needed

No third-party packages are needed (standard library only). The default source is Yahoo's
unofficial chart endpoint: fine for development, not for a public launch.

## Steps 2 and 3: API and web app

    python3 -m venv .venv && .venv/bin/pip install fastapi uvicorn httpx   # once
    .venv/bin/uvicorn backend.api:app --port 8000                            # API
    cd web && npm install && npm run dev                                     # web app on :5173, proxies /api to :8000

- `npm run build` makes a static site in web/build; `npm run map` regenerates web/src/lib/geo.json from world-atlas.
- Deep links for testing: `/?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw`.
- Not built yet (shown as a labeled empty state): company markers on the zoomed map. Why-it-moved text is built but none has been generated, so the panel shows an empty state.

## Step 4a: attribution (contributors)

Contribution = fund weight x company move. Weights come from a holdings CSV that you download from the fund provider yourself (for example the "Download holdings" link on an iShares fund page):

    python3 scripts/import_holdings.py EWJ ~/Downloads/EWJ_holdings.csv --source "iShares EWJ holdings download"
    python3 scripts/import_holdings.py EWJ --fetch-prices --top 10    # company prices, via the same Yahoo chart provider

Restart the API afterwards (results are cached). Until a file is loaded the panel shows an empty state.

## Step 4c: AI explanations

    export ANTHROPIC_API_KEY=...        # in your own shell only, never in a file in this repo
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP --dry-run   # shows the evidence, no API call
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP KR TW        # calls the API (costs money)

The model sees only the measured moves, the top contributors and the event's source titles. Its answer must be
JSON with a label (likely cause / possible cause / no clear cause) and cited source numbers, and code then rejects
anything with a number that is not in the evidence, a number whose direction (up or down) contradicts the evidence,
a cause label with no cited source, a bad citation, or an answer cut off at the token limit.
Rejected answers are stored but never shown. Answers go stale (and stop showing) if the evidence changes.
Explanations are read from the database on each request, so no restart is needed after generating them.

## Documentation
- docs/ARCHITECTURE.md: how the system fits together
- docs/DESIGN.md: each piece in detail (formulas, schemas, components, limits)
- docs/API.md: the backend endpoints and response shapes

## Layout

- backend/symbols.py: the 23 countries and their ETFs
- backend/db.py: SQLite schema and helpers
- backend/providers.py: price provider (Yahoo chart); add others behind the same fetch_daily interface
- backend/metrics.py: move, normal swing, unusualness, event magnitude
- backend/events.py: curated events (dates and text still need verifying)
- backend/explain.py: evidence packet, prompt, output checks
- backend/holdings.py: holdings CSV parser and contribution maths
- backend/api.py: FastAPI server (events, per-country reactions, traces)
- web/: SvelteKit + TypeScript front end
- scripts/: fetch_history.py, check_events.py
