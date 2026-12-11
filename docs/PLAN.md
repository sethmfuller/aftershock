# Aftershock Earth: plan to a public site

Written for the product owner. It says what is built, what is planned, in what order, what blocks each stage, and who does what. Last updated 2026-11-29. For how the system works see [ARCHITECTURE.md](ARCHITECTURE.md); for endpoints see [API.md](API.md); for per-piece detail see [DESIGN.md](DESIGN.md).

## Goal

A public site, online and free to host, where anyone can explore how world events moved 23 countries' markets. The AI explanation text eventually comes from a small model you host, not a paid API. New events are proposed by AI on a schedule and appear only after you approve them.

Clarified decisions:

- "Live" means the site is online. It does not mean streaming prices. Streaming is v2 and out of scope for now.
- Company contributions were hidden from the first public release until licensing was settled. On 2026-11-28 you switched the holdings source to SEC Form N-PORT (public information), so they can be published (see stage 5).
- Hosting is free: Firebase Hosting free plan (Spark), which needs no payment method. Cloud Run needs billing, so no server is deployed.

## What is built today (v1, local only)

- Daily prices for 23 country ETFs and 18 currency pairs (dollar exchange rates for 22 countries), 2019 to now. Currency pairs are in the local SQLite only until a deploy fetch run loads them into Firestore.
- Metrics: window moves, unusualness vs normal volatility, event magnitude, daily traces.
- Thirteen curated events with linked sources (e1 to e8 verified by you on 2026-11-28; e9 to e11, added 2026-11-29, verified by you the same day; e12 Nov 5 tech sell-off and e13 Nov 20 AI sell-off, added 2026-11-29 by Claude from news searches, have unchecked sources and need your verification; when verified, set `checked=True` on their sources and remove them from `UNVERIFIED_EVENTS` in tests/test_api.py).
- FastAPI server (3 read-only endpoints) and SvelteKit app (list, map, tiles, country panel).
- Holdings and contributions for all 23 countries from SEC Form N-PORT, every quarter kept (2019 Q4 to 2026 Q3, 623 reports; in Firestore), with company prices for the top 10 holdings of each report; each event uses the fund's latest report before it. India (2 of 10) and Saudi Arabia (0 of 10) have symbol gaps.
- AI explanation pipeline with code checks. Built and tested with a fake client. No API key, so on 2026-11-29 34 answers were written by Claude Code in a session and stored through `--from-file`, with the same checks, after an audit that cut 40 drafts to 27, and 7 more for e12 and e13 were added under the same rules (see DESIGN.md section 7); the source is `data/explanations_claude_code.json` and the deploy workflow loads that file into Firestore on every run, so they reach the site when the pull request is merged. The same piece of work fixed company moves across holiday gaps (contributors now use the fund's dates; details in DESIGN.md section 6).
- 79 offline tests; svelte-check clean.
- Static export, static-mode front end build and Firebase config (live at <https://aftershock-8ada2.web.app>).
- Firestore store, migration script and GitHub Actions workflow (verified end to end; live).

## Stages

### Stage 1: static export and Firebase Hosting (built 2026-11-28; waiting on you)

Goal: the history explorer online, with no server.

Done (me), see [RUNNING.md](RUNNING.md) for commands. Previewed on a Firebase preview channel and confirmed by you in a browser on 2026-11-28. Not yet deployed to the live URL:

1. `scripts/export_static.py`: runs the API's calculations once per event and country and writes JSON files with the same shapes the API returns: `events.json`, `events/{id}.json`, `events/{id}/{code}.json`. Flag `--no-holdings` leaves out contributors, and the country panel shows a labelled "unavailable" state instead.
2. Front end: read `/data/*.json` instead of `/api/*` for the public build (a build-time switch; local dev keeps using the API).
3. `firebase.json` and `.firebaserc` for static hosting of the SvelteKit build plus the data files.
4. Update docs (API.md, DESIGN.md, ARCHITECTURE.md, RUNNING.md, CLAUDE.md status) and add tests for the export.

Work (you):

1. Done: Firebase project `aftershock-8ada2` created and set in `.firebaserc`; Firebase CLI installed and logged in.
2. Say when to go live. I deploy only on your explicit instruction (`firebase deploy --only hosting`).

Blockers: none. You accepted the price-data licensing risk (Yahoo's endpoint is unofficial) on 2026-11-28. The live deploy is the remaining step.

### Stage 1b: data in the cloud and automated deploy (done and live 2026-11-28)

Goal: the data lives in Firestore and GitHub Actions rebuilds and deploys the site, so nothing depends on your computer. Decided by you: Firestore (free on the Spark plan, no payment method).

Done: Firestore database created (location `nam5`, your choice), local credentials set up, data migrated (63 symbols, 122,686 price rows, 4 funds, 832 holdings), and the export from Firestore matches the export from SQLite file for file. Export from Firestore takes about 70 seconds (one network read per explanation lookup).

Done (me): `backend/firestore_store.py` and a store switch in `backend/db.py` (any `--db` or `AFTERSHOCK_DB` takes `firestore://aftershock-8ada2`); `scripts/migrate_to_firestore.py`; `firestore.rules` (deny all clients); `requirements.txt`; `.github/workflows/deploy.yml` (tests, fetch on schedule, export with no holdings, a check that no holdings leak, build, deploy); docs. Tested offline with a fake client and against the real Firestore.

Work (you), in order; commands are in [RUNNING.md](RUNNING.md):

1. Done: Firestore database, `gcloud auth application-default login`, migration, comparison.
2. Done 2026-11-28: service account `aftershock-ci@aftershock-8ada2.iam.gserviceaccount.com` (roles Firebase Hosting Admin, Cloud Datastore User, Firebase Rules Admin, Service Usage Consumer) and its key stored as the repository secret `GCP_SERVICE_ACCOUNT` (piped in, never written to a file). The key expires 2028-11-27; rotate it before then.
3. Done 2026-11-28: workflow pushed and run end to end (push deploy, then a manual run with "Fetch new prices"). Yahoo served all 23 ETFs to GitHub's servers, new prices and the fetch log landed in Firestore, and the live site at <https://aftershock-8ada2.web.app> serves the export with holdings hidden. The first manual run exposed a bug (the fetch script ignored `AFTERSHOCK_DB` and wrote to a throwaway file); fixed in commit 2f25dd3.
4. Remaining: the scheduled weekday run (22:30 UTC) has not fired yet; check the Actions tab after the first one. Turn on branch protection for `main` (anyone who can push can deploy and write to the database); the pull-request checks in `pr.yml` can be made required there.

Open items and limits: Yahoo could still start blocking GitHub's servers (the scheduled fetch would fail loudly and nothing would deploy); the events still live in `backend/events.py` and move to Firestore in stage 3; the iShares holdings go into the private database (personal-use files, never exported publicly); pull-request preview deploys are not set up.

### Stage 2: verify content before launch (you, with my help)

- Done 2026-11-28 (you): all event dates, notes and source links verified and marked `checked`; price-data licensing risk accepted for the public site; the name "Aftershock" judged fine for now (superseded 2026-11-28: renamed Aftershock Earth, domain aftershock.earth, because aftershock.com is taken); the preview site looked good in a normal browser.
- Still open: (done 2026-11-28: aftershock.earth registered at GoDaddy and connected to Firebase Hosting; A and TXT records set, the parked A record removed; the Firebase project id and web.app URL keep the old name); stronger primary sources (central bank, FDIC, WHO, White House, HM Treasury) would improve the evidence; events have short notes but no longer summaries; (done 2026-11-29: each event's epicentre, once the map ripple's starting point (the ripple was removed 2026-12-01), in `EPICENTRES` in backend/events.py, drafted by Claude and confirmed by you); `npm run dev` in a normal browser is unconfirmed.

### Stage 3: AI-curated events with your approval (planned, not started)

Goal: new events are found and drafted automatically on a schedule you set; nothing appears on the site until you approve it.

Decided by you (2026-11-28): a command-line review for now, with an admin dashboard later; GDELT for news (free, about three months back, so it finds new events, not historical ones); the job runs on a schedule you choose.

Work (me):

1. Move events out of `backend/events.py` into the database: an `events` table with a status (`pending`, `approved`, `rejected`) and an `event_sources` table with a `checked` flag. The current eight events are imported as approved (their sources keep their verified state). The API and the static export show approved events only.
2. `scripts/scan_events.py`: after the price fetch, finds recent trading days where many countries moved unusually, using the existing unusualness measure. The threshold is tuned so the eight known events would have been found. Days already covered by an event are skipped.
3. Drafting: for each candidate day, fetch headlines around that date from GDELT's documented article search API. The model sees only the measured moves and those headlines (title, outlet, date, link) and proposes a title, category, first trading day, a short note and the headlines that support it, or says there is no clear event. Code checks like the explanation checks: cited headlines must be ones it was given, the date must be in the window, no numbers outside the evidence. Saved as `pending`.
4. `scripts/review_events.py`: shows each pending draft with its market moves and links; you approve (optionally editing title, note or date), reject or skip, and mark each source checked. The decision and its date are stored.
5. One scheduled job: fetch prices, scan, draft. Review stays manual.
6. Tests and docs.

Work (you): choose the schedule; review pending events; deploy after approving (new events reach the site with the next static export and deploy).

Model: Claude to start (a few calls per run; I will ask before enabling paid calls), or the small local model once stage 4 has measured it.

Where the schedule runs:

| Option | Cost | Notes |
| --- | --- | --- |
| launchd on your Mac (recommended first) | Free | Runs only while the Mac is awake; can use a local model. |
| GitHub Actions scheduled workflow | Free at this volume | Mac can be off; cannot run a local model, so drafting needs a paid API with its key stored in GitHub secrets. |
| Cloud Scheduler + Cloud Run | Needs a billing account | The most "always on"; not free-tier friendly. |

Limits: GDELT reaches about three months back and its coverage varies by language and region. Only headlines and links are shown, never article text. An AI draft can be wrong, which is what the approval step and the checks are for.

Later: an admin dashboard replaces the command-line review. It runs locally first; putting it online needs authentication and a server.

### Stage 4: explanations with a small local model (not started)

Goal: AI text without a paid API, generated offline and exported as static data.

Work (me): add a local-model option (Ollama on your Mac, 8 GB RAM) to `generate_explanations.py` using the same evidence packet and the same code checks. Run the same cases through Claude and the small model and compare how many pass the checks.

Work (you): first run the real Claude path for e1 JP KR TW with `ANTHROPIC_API_KEY` set in your own shell (never in a file), and read the results. Ask before any large paid run (about 184 calls for all events and countries).

Blocker: the small model must be measured against the output checks before it replaces Claude. If it fails too often, explanations stay Claude-generated offline or are left out of the public site.

### Stage 5: contributions (built and live 2026-11-28)

Status: holdings now come from SEC Form N-PORT, which the SEC allows to be copied and redistributed with citation, so company contributions can be shown publicly. Built: `backend/nport.py`, `backend/figi.py` (ISIN to Yahoo symbol through OpenFIGI), `scripts/import_nport.py`, `fetch_history.py --with-holdings`, a panel line showing how much of the fund has prices, and a deploy-workflow guard that fails if any published holding cites a source other than SEC Form N-PORT. Loaded and checked against the real 2026 Q3 data set (223 symbols mapped, 194 with prices; contribution sums land near each fund's move, e.g. Korea -6.2 points against -5.4% on 2024-08-05). Published by the deploy run for commit 6cf6e7c; the live site serves contributions for 22 of 23 countries (Saudi Arabia shows an empty state) and every exported holding cites SEC Form N-PORT.

Per-quarter holdings (2026-11-29, branch `per-quarter-holdings`): holdings are stored per fund and report date (SQLite `holdings` keyed by etf, as_of, ticker; Firestore `holding_reports/{etf}_{as_of}`), `import_nport.py` takes several data sets at once, and `api._contributors` picks the latest report dated on or before the event (`holdings.pick_report`), stating the gap in the panel. Imported the 11 data sets you downloaded (2024 Q1 to 2026 Q3: 253 reports, 336 ISINs mapped, 292 of 312 company symbols priced) and copied them to Firestore. The daily refresh now covers only the companies in each fund's latest report. Done 2026-11-29: the 2019 Q4 to 2023 Q4 data sets were loaded too (623 reports), so e3 to e6 use a report from before the event. The branch was merged and deployed; the live JSON was checked (e3 US 2022-06-30 report, e3 JP 2022-08-31, e9 to e11 and e5 DE have contributors, Saudi Arabia shows an unavailable state). The old Firestore `holdings` collection (23 documents, unused) was deleted. Companies that were delisted or acquired have no Yahoo prices, so older reports cover less of the fund than the newest one.

Open: India and Saudi Arabia symbol mapping (Yahoo tickers differ from OpenFIGI's; the NSE publishes an official equity list with ISINs that could be used, not yet checked); a few US-only listings (Spotify, Nu Holdings, Nebius, AerCap, Check Point) have no home-exchange listing; weights follow the fund's quarterly filings, so import each new quarter; company HQ coordinates for map markers; OpenFIGI's terms do not clearly cover its ticker field (used for symbols only, never shown).

Research behind the decision, 2026-11-28 (terms read from the pages; not legal advice):

Research, 2026-11-28 (terms read from the pages; not legal advice):

- iShares / BlackRock site terms (<https://www.blackrock.com/corporate/compliance/terms-and-conditions>, US residents, New York law, no last-updated date): content is "solely for your personal, non-commercial use"; downloading is allowed "for your personal use"; you may not "distribute, modify, transmit, reuse, repost, or use the content of this Website for public or commercial purposes" without BlackRock's written permission; robots and scrapers are prohibited. Holdings data is not mentioned specifically. The report-download tool page says "The downloaded data is for your internal use only." Conclusion: the downloaded iShares files cannot be republished on the public site without written permission, and our private use is within the terms. The terms name no permission process; the only contact is <webmaster@blackrock.com> (general), so a request would be an email to BlackRock.
- SEC Form N-PORT data sets (<https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets>): the SEC says "Information presented on sec.gov is considered public information and may be copied or further distributed by users of the web site without the SEC's permission" and asks for citation (<https://www.sec.gov/about/privacy-information>). This is the one source found that clearly allows redistribution. The iShares country ETFs are US-registered funds, so they file N-PORT. Drawbacks: published quarterly as ZIP files of about 440 MB each (2019 Q4 to 2026 Q3), so holdings lag; the page lists no fields (the readme could not be read here; N-PORT is believed to carry holding name, ISIN or CUSIP, value and percent of net assets, but no ticker, which still needs checking); a map from identifiers to Yahoo symbols is needed; SEC automated access is limited to 10 requests per second and "unclassified" bots are not allowed, so download the files by hand or with a declared client.
- Decision 2026-11-28 (you): switch company holdings to SEC Form N-PORT. Fields confirmed from the SEC readme (<https://www.sec.gov/files/nport_readme.pdf>): FUND_REPORTED_INFO (SERIES_NAME, SERIES_ID, NET_ASSETS), SUBMISSION (REPORT_DATE, FILING_DATE, SUB_TYPE), FUND_REPORTED_HOLDING (ISSUER_NAME, ISSUER_CUSIP, PERCENTAGE of net assets, ASSET_CAT, PAYOFF_PROFILE, INVESTMENT_COUNTRY, CURRENCY_CODE) and IDENTIFIERS (IDENTIFIER_ISIN, IDENTIFIER_TICKER, both nullable). There is no exchange field, so the Yahoo symbol cannot be built the way the iShares importer builds it; mapping holdings to price symbols is the open problem. The SEC blocks direct script downloads of the ZIPs (HTTP 403 for a generic client name), so you download the quarterly file in a browser. Steps: you download the latest `*_nport.zip`; I inspect it for our funds and see how many holdings carry a ticker; then build `scripts/import_nport.py`, a symbol mapping, tests and docs; then re-run the Stage 1b export without holdings hidden only after the licensing note is satisfied (N-PORT is public, so the check in the workflow can be relaxed per source).
- Commercial APIs (for example Intrinio) typically allow display to your own end users but not redistribution of raw data, and cost money. Not chosen.
- Not yet researched: Yahoo's own terms for displaying company prices (the ETF price risk was accepted on 2026-11-28; company prices come from the same endpoint).

### Stage 6: v2 live mode (out of scope for now)

Streaming prices and contagion order. Needs a data source with display rights, a server and hosting that free tiers may not cover, and ideally local index data for market open times.

## Small open items

Not tied to a stage; pick up when convenient.

- The original brief aimed for 15 to 20 curated events (there are 8; stage 3 adds more over time) (currency history alongside the ETFs: done 2026-11-29 on branch `small-fixes-and-currency`; it reaches the live site after that branch is merged and a deploy run with "Fetch new prices" has loaded the pairs into Firestore).
- Visitor analytics: Google Analytics 4 added 2026-12-01 on branch `add-google-analytics` (measurement ID `G-TT2HC7KF35`; stats appear after the branch is merged and deployed). A cookie notice (Accept or Decline, shown to every visitor) gates it, added the same day: nothing loads from Google until accepted. Open: a way to change the choice later (a footer link), and whether to mention analytics elsewhere on the site.
- Refusal fallbacks for the explanation model are off. Current API guidance is to turn them on for Opus 5.5; they cost something only when a request is refused. Your call.

- Portfolio lens (2026-12-01, same branch): visitors enter a country mix and see how it would have moved (docs/DESIGN.md). Open: it uses country ETFs, not real holdings (three equal-share ready-made mixes were added 2026-12-10). The map ripple (WebGL shockwave and CSS rings) was removed the same day at the owner's request; the epicentre data in `EPICENTRES` and the API is now unused and can be deleted if the owner wants. The pane-wide quake on switching events was removed 2026-12-01 as well.
- Compare view (2026-12-01, branch `add-compare-view`): one country or the portfolio mix across every event at the chosen window (docs/DESIGN.md). Open: no sort or filter on the rows, and no tooltip text for it in `tips.ts`.
- Design revamp and new views (2026-12-10, branch `revamp-ui`, merged and deployed 2026-12-10 at the owner's request): the owner asked for a complete rework of the look. New dark design (docs/DESIGN.md section 11), and four additions worked out in the browser from data the API already returns (section 4): a day-by-day replay of the map driven by the world trace, a "spread" strip of every country on one line, a chart of every country's path, and a Patterns view of every country against every event; the country panel gained a cumulative reaction chart, the lowest close and the first close back above the pre-event level. Decisions made in this work: the replay is not kept in the address; the earlier "flat gray" look and the mock file are no longer the reference; no ripple or shake was brought back (both were removed at the owner's request on 2026-12-01). Open: the home-screen icons, favicon and manifest still use the old colours; no preview image for shared links; the new look was checked in headless Chromium at 1440, 1680 and a Pixel 5 frame only, not in Safari or on a real phone; "moves most like" rests on thirteen events; the figures in `web/src/lib/frame.ts` have browser tests but no unit tests.

## Open risks

| Risk | Effect | Owner |
| --- | --- | --- |
| Yahoo endpoint is unofficial; free data tiers are non-commercial | Public display of prices may not be allowed | You decide; I can research alternatives |
| iShares files: personal or internal use, no public reuse without written permission (terms read 2026-11-28) | Never published; replaced by SEC N-PORT as the public source | Workflow guard blocks any other source |
| US-listed ETFs trade in US hours | Asian and European timing can be a day off; the UI says so | Revisit with local index data in v2 |
| Small model quality unknown | May not replace Claude | Measured in stage 4 |
| AI-drafted events could be wrong | A false event or bad link reaches the site | Approval step and code checks; you review every draft |
| Firebase free limits (about 10 GB storage, 360 MB/day transfer) | A traffic spike could hit the daily cap | Watch after launch |

## Order at a glance

1. Stage 1 and 1b (static export, Firebase config, Firestore and the workflow are written; Firestore setup, the CI secret and the first deploy remain), with stage 2 (verification, done).
2. Stage 3 (AI-curated events), so the site keeps growing after launch.
3. Stage 4 (small model), after you read the first real explanations.
4. Stage 5 (contributions): live.
5. Stage 6 later.

- Mobile layout done (2026-11-28): tabbed panes, bottom bar, phone-first Reaction pane (docs/DESIGN.md). Checked in a 390px-wide frame in Brave only; not yet on a real phone or Safari. Pinch-zoom on the map was added 2026-12-01 (branch `remove-shockwave-add-pinch-and-portfolio`); tested with emulated touch only, not on a real phone.
- Polish pass done (2026-11-28): URL kept in sync with the view, favicon and share tags (no preview image yet), map hover label, country dropdown, loading skeleton and retry. Also fixed a regression where the centre panel would not scroll on desktop.
- Second polish pass done (2026-11-28): j/k and 1-4 keys, Share button, home-screen manifest and icons, legend with real step sizes, scroll reset on event change, map screen-reader values.
- Event search, swipe between mobile panes and a 24-test Playwright suite added (2026-11-29). Pull-request workflow added (`.github/workflows/pr.yml`: Python tests, type check, build, browser tests; no deploy, no secrets). Next, you: once it has run on a first pull request, turn on branch protection for `main` and require the "Python tests" and "Type check, build and browser tests" checks.
