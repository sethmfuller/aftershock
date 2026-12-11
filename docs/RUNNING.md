# Running Aftershock Earth

Setup and commands for running Aftershock locally. Run everything from the project root unless a command says otherwise. For how the pieces fit together see [ARCHITECTURE.md](ARCHITECTURE.md); for the plan see [PLAN.md](PLAN.md).

## Setup (once)

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    cd web && npm install

The price and holdings scripts use only the Python standard library with the SQLite store; the API, the export and the Firestore store need the packages above. Generating explanations also needs the `anthropic` package (`.venv/bin/pip install anthropic`).

## Price history

    python3 scripts/fetch_history.py          # daily history for the 23 country ETFs and 18 currency pairs into data/aftershock.db
    python3 scripts/check_events.py           # prints the computed reaction table for each event

`fetch_history.py` fetches only what is new since the last run, so it is safe to re-run. Currency pairs (`XXX=X` and `XXXUSD=X`, see `CURRENCY_SYMBOLS` in `backend/symbols.py`) are fetched with the ETFs; the scheduled and manual deploy runs include them, so the first run after the currency change downloads their history into Firestore. Options: `--symbols`, `--start` (default 2019-01-01), `--end`, `--full` (refetch the whole range), `--db`.

The source is Yahoo's unofficial chart endpoint: fine for development, not cleared for a public site.

## API and web app

    .venv/bin/uvicorn backend.api:app --port 8000     # API on :8000
    cd web && npm run dev                              # web app on :5173, proxies /api to :8000

The API caches its results, so restart it after fetching prices or importing holdings.

Other web commands (run in `web/`):

- `npm run build`: static site in `web/build`.
- `npm run check`: svelte-check with strict TypeScript.
- `npm run map`: regenerates `web/src/lib/geo.json` from world-atlas.

Deep links (the address also updates as you use the app): `/?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw&tab=country`. `view` is `tiles`, `compare` or `patterns` (omitted for the map); `pf=JP:40,US:60` sets the portfolio mix and `cmp=mix` makes the compare view use it.

## Cloud data (Firestore)

The cloud copy of the data is Firestore in project `aftershock-8ada2`. Every script that takes `--db`, and the API and export through `AFTERSHOCK_DB` (which is also the default for the `--db` options), accepts `firestore://aftershock-8ada2` in place of a file path.

One-time setup (you):

1. In the Firebase console open the project, Build, Firestore Database, Create database (location `nam5`, production mode; the location cannot be changed later). This also enables the API.
2. Install the Google Cloud CLI and sign in for local scripts: `brew install --cask google-cloud-sdk`, then `gcloud auth application-default login` and `gcloud auth application-default set-quota-project aftershock-8ada2`. This stores credentials outside the repository.
3. Copy the local data up: `.venv/bin/python scripts/migrate_to_firestore.py firestore://aftershock-8ada2 --dry-run`, then again without `--dry-run`.

Then, for example:

    AFTERSHOCK_DB=firestore://aftershock-8ada2 .venv/bin/python scripts/export_static.py
    .venv/bin/python scripts/fetch_history.py --db firestore://aftershock-8ada2

An export from Firestore takes about a minute. Free quota (Spark): 50,000 reads and 20,000 writes a day. A daily fetch uses about 63 reads and 126 writes; an export about 70 reads.

## Automated deploy (GitHub Actions)

`.github/workflows/deploy.yml` (pushes to `main` and the weekday schedule; pull requests use `pr.yml` and do not deploy) fetches prices, loads the hand-written explanations from `data/explanations_claude_code.json` into Firestore, exports, builds and deploys without your computer (see ARCHITECTURE.md section 5). Setup (you), after the Firestore steps above:

1. Done once for this project (service account `aftershock-ci`); to redo it, create a service account for CI with the roles Firebase Hosting Admin, Cloud Datastore User, Firebase Rules Admin and Service Usage Consumer, and create a JSON key for it (Google Cloud console, IAM, Service Accounts). Keep the key file out of the repository.
2. Store it as a repository secret named `GCP_SERVICE_ACCOUNT`: `gh secret set GCP_SERVICE_ACCOUNT < path/to/key.json`, then delete the key file.
3. Run it once by hand: GitHub, Actions, "Refresh data and deploy", Run workflow (tick "Fetch new prices" to test Yahoo from GitHub's servers).

If Yahoo blocks the runner, the fetch step fails and nothing deploys; the site keeps its last version.

## Public static site (Firebase Hosting, from your computer)

No server is needed online. Export the data, build in static mode, then deploy:

    .venv/bin/python scripts/export_static.py                   # writes web/static/data/ (git-ignored)
    cd web && npm run build:public                              # site plus data in web/build
    cd .. && firebase deploy --only hosting                     # you run this; needs the Firebase CLI and login

`--no-holdings` leaves out company contributions (and explanations written from them) if you ever need that. Options: `--out`, `--db`. `.firebaserc` names the Firebase project; change it to deploy somewhere else. Re-run all three steps whenever prices, events or explanations change. Plain `npm run build` still reads `/api` at runtime, but it also copies any exported `static/data` into `build/`.

## Holdings (company contributions)

Contribution = fund weight x company move. Holdings come from SEC Form N-PORT, which is public information. Every quarter's report is kept, so an event uses the weights from the report before it. Import each new quarter when its data set appears, and import older quarters to cover older events (2019 Q4 onward; the SEC lists them all on the same page):

1. In a browser open <https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets> and download the quarters you want (each a ZIP of about 440 MB). The SEC blocks scripted downloads. Keep them together, for example in `~/Downloads/`.
2. Read it and map symbols without writing anything, to check:

        .venv/bin/python scripts/import_nport.py ~/Downloads/2026q3_nport.zip --dry-run

3. Import it, fetch the company prices, then copy to the cloud copy:

        .venv/bin/python scripts/import_nport.py ~/Downloads/20*_nport.zip --fetch-prices      # one or many data sets
        .venv/bin/python scripts/migrate_to_firestore.py firestore://aftershock-8ada2

Each `DATASET` may be a ZIP or an extracted folder; the order does not matter. Options: `--etf EWJ EWY` (only those funds), `--top N` (how many of the largest holdings get a price symbol, default 10), `--db`. Reading takes about 1.5 minutes per data set, mapping a few minutes (OpenFIGI allows 25 requests a minute; each ISIN is mapped once across all data sets) and fetching prices about as long again (11 quarters, 336 ISINs and 312 symbols took about 15 minutes in all). Every report is stored per fund and report date: importing a data set replaces the same dates and keeps the others, and an amendment filed later replaces the original. Restart the API afterwards. A fund with no filing in a data set is reported and left unchanged. The migration copies every report to the `holding_reports` collection; the old `holdings` collection is no longer used and can be deleted once this version is deployed.

The daily workflow keeps the company prices current (`fetch_history.py --with-holdings`). It refreshes only the companies in each fund's latest report, so older quarters' companies keep the history already stored. Only the weights need the quarterly import.

The older importer (`scripts/import_holdings.py`, for a fund provider's own CSV or `.xls`) is for private use only: iShares terms do not allow publishing that data, and the deploy workflow refuses to publish any holding whose source is not SEC Form N-PORT.

## AI explanations

Set your key in your own shell only, never in a file in this repo:

    export ANTHROPIC_API_KEY=...
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP --dry-run   # shows the evidence, no API call
    .venv/bin/python scripts/generate_explanations.py --event e1 --country JP KR TW        # calls the API (costs money)

No API key? Write the answers yourself (or have Claude Code write them in a session) as a JSON list of `{"event", "country", "label", "text", "cited_sources"}` and store them with `.venv/bin/python scripts/generate_explanations.py --from-file answers.json`. Each answer goes through the same evidence checks and is stored under the model name `claude-code-session`, which the panel shows. The script exits non-zero if any answer is rejected. The answers written so far are in `data/explanations_claude_code.json`; re-run that file after rebuilding the database.

Options: `--all` (every event and country; needed when no `--event` or `--country` is given), `--min-z` (only countries at least this unusual), `--model`, `--force` (regenerate answers that are still current).

Answers that fail the code checks are stored but never shown, and answers go stale when their evidence changes. The API reads explanations on each request, so no restart is needed. The checks are described in [DESIGN.md](DESIGN.md), section 7.

## Tests

    python3 -m unittest discover -s tests     # offline, no network or API key needed
    cd web && npm run check && npm run build

## Browser tests

    cd web && npm run test:e2e

Builds the static site (`npm run build:public`, which needs the exported data in `web/static/data`, see above), serves it on port 4174 and runs the desktop and phone tests. First time only: `npx playwright install chromium`, or point `PW_CHROME` at a browser you already have, for example `PW_CHROME="/Applications/Brave Browser.app/Contents/MacOS/Brave Browser" npm run test:e2e`. Pull requests run them automatically (`.github/workflows/pr.yml`): it downloads the live site's published data with `python scripts/fetch_published_data.py` (no secrets), builds, then runs the tests with `SKIP_BUILD=1` because it has already built. Run that script yourself to test against the live data instead of your own export.
