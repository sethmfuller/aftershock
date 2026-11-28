# Running Aftershock

Setup and commands for running Aftershock locally. Run everything from the project root unless a command says otherwise. For how the pieces fit together see [ARCHITECTURE.md](ARCHITECTURE.md); for the plan see [PLAN.md](PLAN.md).

## Setup (once)

    python3 -m venv .venv && .venv/bin/pip install fastapi uvicorn httpx
    cd web && npm install

The price and holdings scripts use only the Python standard library. The API needs the packages above. Generating explanations also needs the `anthropic` package (`.venv/bin/pip install anthropic`).

## Price history

    python3 scripts/fetch_history.py          # daily history for the 23 country ETFs into data/aftershock.db
    python3 scripts/check_events.py           # prints the computed reaction table for each event

`fetch_history.py` fetches only what is new since the last run, so it is safe to re-run. Options: `--symbols`, `--start` (default 2019-01-01), `--end`, `--full` (refetch the whole range), `--db`.

The source is Yahoo's unofficial chart endpoint: fine for development, not cleared for a public site.

## API and web app

    .venv/bin/uvicorn backend.api:app --port 8000     # API on :8000
    cd web && npm run dev                              # web app on :5173, proxies /api to :8000

The API caches its results, so restart it after fetching prices or importing holdings.

Other web commands (run in `web/`):

- `npm run build`: static site in `web/build`.
- `npm run check`: svelte-check with strict TypeScript.
- `npm run map`: regenerates `web/src/lib/geo.json` from world-atlas.

Deep links for testing: `/?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw`.

## Public static site (Firebase Hosting)

No server is needed online. Export the data, build in static mode, then deploy:

    .venv/bin/python scripts/export_static.py --no-holdings     # writes web/static/data/ (git-ignored)
    cd web && npm run build:public                              # site plus data in web/build
    cd .. && firebase deploy --only hosting                     # you run this; needs the Firebase CLI and login

Use `--no-holdings` for any public release (company contributions are hidden until licensing is settled). Options: `--out`, `--db`. `.firebaserc` names the Firebase project; change it to deploy somewhere else. Re-run all three steps whenever prices, events or explanations change. Plain `npm run build` still reads `/api` at runtime, but it also copies any exported `static/data` into `build/`.

## Holdings (company contributions)

Contribution = fund weight x company move. Download the fund's holdings file yourself from the provider (for example "Download holdings" on an iShares fund page; `.csv` or `.xls`), then:

    python3 scripts/import_holdings.py EWJ ~/Downloads/EWJ_holdings.csv --source "iShares EWJ holdings download"
    python3 scripts/import_holdings.py EWJ --fetch-prices --top 10     # prices for the top 10 holdings

Options: `--start` (default 2019-01-01), `--db`. Restart the API afterwards. Countries without a holdings file show an empty state.

## AI explanations

Set your key in your own shell only, never in a file in this repo:

    export ANTHROPIC_API_KEY=...
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP --dry-run   # shows the evidence, no API call
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP KR TW        # calls the API (costs money)

Options: `--all` (every event and country; needed when no `--event` or `--country` is given), `--min-z` (only countries at least this unusual), `--model`, `--force` (regenerate answers that are still current).

Answers that fail the code checks are stored but never shown, and answers go stale when their evidence changes. The API reads explanations on each request, so no restart is needed. The checks are described in [DESIGN.md](DESIGN.md), section 7.

## Tests

    python3 -m unittest discover -s tests     # offline, no network or API key needed
    cd web && npm run check && npm run build
