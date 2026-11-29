# Aftershock Earth (aftershock.earth): instructions for Claude Code

Read AFTERSHOCK_BRIEF.md first (product, design tokens, formulas, architecture, data sources). Open aftershock-mock.dc.html as the visual reference (a Claude Design canvas file: a spec to rebuild from, not code to ship).

Where things live:

- docs/PLAN.md: the plan. Stages, order, who does what, open items, risks and product decisions. It is the only place the plan is written down; this file points to it and does not repeat it. Read it before choosing what to work on.
- docs/RUNNING.md: setup and run commands for every script.
- docs/ARCHITECTURE.md, docs/DESIGN.md, docs/API.md: the system as built.
- README.md: a short summary of the application, nothing more.

## Status (what exists today)

- Done and verified: price download (23 ETFs, daily, 2019 to now, from Yahoo's chart endpoint); metrics (volatility 0.7 to 2.9 percent a day, plausible); curated events; FastAPI server (backend/api.py); SvelteKit app in web/ with the world map (Natural Earth, precomputed paths, zoom), tile view and three panes; holdings importer and contributions; curated source links; evidence-only explanation generator (checks reject invented numbers, including small ones with a unit, and reversed directions). 56 offline Python tests pass, 24 Playwright browser tests pass (`npm run test:e2e` in web/); pull requests run all tests and the build in .github/workflows/pr.yml (no deploy, no secrets; not yet run on a real pull request), svelte-check is clean. Static export (scripts/export_static.py, `npm run build:public`, firebase.json) is built and was previewed on a Firebase preview channel (looked good in a browser); the live deploy has not been run. Events e1 to e8 and their sources are marked verified by the owner (2026-11-28); e9 to e11 (Israel, Turkey, China; added 2026-11-29) are not yet verified and their source links are unchecked; the owner accepted the price-data licensing risk.
- Built but has no data yet:
  - AI explanations: need ANTHROPIC_API_KEY in the user's shell (never in a file). Nothing has been generated, and the real API call is untested (tests use a fake client). Refusal fallbacks are not enabled. The request uses max_tokens 16000 and effort medium; a cut-off answer is rejected.
  - Contributors: all 23 funds have holdings from SEC Form N-PORT, every quarter kept (29 data sets, 2019 Q4 to 2026 Q3, report dates 2019-09-30 to 2026-07-31, 623 reports, 27 to 28 per fund, loaded into SQLite and Firestore 2026-11-29; loaded by scripts/import_nport.py; the user downloads the quarterly ZIPs in a browser because the SEC blocks scripts). Each event uses the fund's latest report dated before it. ISINs are mapped to Yahoo symbols through OpenFIGI; the top 10 holdings of each report have prices where Yahoo has them (price fetch for the older reports had some Yahoo 404s for delisted or non-US symbols, e.g. Saudi and Indian ones; India 2 of 10 and Saudi Arabia 0 of 10 are gaps; Nordea's Yahoo symbol differs from OpenFIGI's). SPY does not file N-PORT, so the US uses the iShares Core S&P 500 ETF. The old iShares files are personal-use only and must never be published; the deploy workflow fails if a published holding cites any source other than SEC Form N-PORT. The live site (https://aftershock-8ada2.web.app, since commit 6cf6e7c) still shows the old single-report contributors (22 of 23 countries; Saudi Arabia is empty) until the per-quarter branch is merged and deployed; the new reports are already in Firestore (`holding_reports`; the old `holdings` collection is unused after the merge and can be deleted). Import each new quarterly N-PORT data set by hand (docs/RUNNING.md).
- Cloud data and CI (live, verified end to end 2026-11-28; Firestore in nam5, site at https://aftershock-8ada2.web.app, Yahoo reachable from GitHub runners): Firestore store (backend/firestore_store.py; `firestore://aftershock-8ada2` anywhere a database path is accepted), scripts/migrate_to_firestore.py, firestore.rules, requirements.txt, .github/workflows/deploy.yml. CI service account `aftershock-ci` and the `GCP_SERVICE_ACCOUNT` secret exist (key expires 2028-11-27). The scheduled weekday run has not fired yet. Branch protection on main is not set up. SQLite stays for tests and offline work.
- Name: renamed from Aftershock to Aftershock Earth (2026-11-28; aftershock.com is taken). The domain aftershock.earth (GoDaddy DNS) is connected to Hosting and live. Project id, repo and file names keep "aftershock".
- Firebase: project `aftershock-8ada2` (in `.firebaserc`), CLI logged in, Hosting site exists. Deploy only when the owner says so.
- Not built: AI-curated events, company markers on the zoomed map (the map says so).
- Findings to keep in mind:
  - US-listed ETFs trade in US hours, so Asian and European reactions can land a day late or early. Aug 5 2024 shows Taiwan and Korea as most unusual, not Japan; Japan's contributions do not add up to the EWJ move because company moves use Tokyo closes. Decision: keep the numbers, state the caveat in the UI (done), revisit with local index data in v2.
  - The tariff event is dated 2025-04-03 (first trading day after the Apr 2 announcement).
  - Finnhub free news covers about a year and is US only, so it cannot cover the past events; GDELT article search is limited to about 3 months. Headlines for the current events were curated by hand.
  - e7 and e8 are recent: their +1 week / +1 month windows fill in as days pass (re-run fetch_history.py and restart the API). Until then the UI shows n/a and disables those windows.
  - `npm run dev` showed a blank page in headless Brave while the production build worked; not yet confirmed in a normal browser.
- Technical decisions: front end is SvelteKit 3 + TypeScript in web/ (config in vite.config.ts, with a `$lib` alias); backend is a separate FastAPI service that Vite proxies /api to; flat gray design with blue (rose) and red (fell), no orange; serif type only in the event list titles and the big event headline; US-listed country ETFs represent countries. Product decisions are in docs/PLAN.md.

## Conventions

Keep code simple and typed. Do not fabricate data or sources in the UI: placeholder text must be labeled. Never state a cause the evidence does not support. Do not commit unless asked. Ask before adding paid services, and never put API keys in files or ask the user to paste them into chat. Do not scrape sites or work around access blocks (a Yahoo crumb workaround was blocked); use official downloads or documented APIs.

## Keeping documents current

Any change that alters behaviour, structure, data shapes, constants or limits must update the matching documents in the same piece of work, before reporting it done. Do not leave them for later.

- docs/PLAN.md: whenever a step is finished, a decision is made, a task, open item or blocker appears, or the order changes. Never copy the plan into CLAUDE.md or README.md.
- docs/API.md: any change to an endpoint, response field, status value, error or caching behaviour.
- docs/DESIGN.md: any change to a formula or constant, database table, parser, prompt or output check, component, colour scale, script or test file, and the limitations table.
- docs/ARCHITECTURE.md: any change to components, data flow, runtime topology, key decisions, security or known constraints.
- docs/RUNNING.md: any change to run commands, setup or script usage.
- README.md: only when what the application is or does changes.
- CLAUDE.md: Status whenever it changes (for example data loaded, a piece built, a new finding).
Check the docs against the code (read the code, or call the real endpoint) rather than from memory, and remove statements that are no longer true. If a change touches no documents, say so in one line when reporting it.
