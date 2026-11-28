# Aftershock: plan to a public site

Written for the product owner. It says what is built, what is planned, in what order, what blocks each stage, and who does what. Last updated 2026-11-28. For how the system works see [ARCHITECTURE.md](ARCHITECTURE.md); for endpoints see [API.md](API.md); for per-piece detail see [DESIGN.md](DESIGN.md).

## Goal

A public site, online and free to host, where anyone can explore how world events moved 23 countries' markets. The AI explanation text eventually comes from a small model you host, not a paid API. New events are proposed by AI on a schedule and appear only after you approve them.

Clarified decisions:

- "Live" means the site is online. It does not mean streaming prices. Streaming is v2 and out of scope for now.
- Company contributions are hidden from the first public release until licensing is settled.
- Hosting is free: Firebase Hosting free plan (Spark), which needs no payment method. Cloud Run needs billing, so no server is deployed.

## What is built today (v1, local only)

- Daily prices for 23 country ETFs, 2019 to now, in SQLite.
- Metrics: window moves, unusualness vs normal volatility, event magnitude, daily traces.
- Eight curated events with linked sources (verified by you on 2026-11-28).
- FastAPI server (3 read-only endpoints) and SvelteKit app (list, map, tiles, country panel).
- Holdings and contributions for Japan, Korea, Taiwan and the United States only.
- AI explanation pipeline with code checks. Built and tested with a fake client. Nothing generated yet.
- 42 offline tests; svelte-check clean.
- Static export, static-mode front end build and Firebase config (live at https://aftershock-8ada2.web.app).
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
3. Done 2026-11-28: workflow pushed and run end to end (push deploy, then a manual run with "Fetch new prices"). Yahoo served all 23 ETFs to GitHub's servers, new prices and the fetch log landed in Firestore, and the live site at https://aftershock-8ada2.web.app serves the export with holdings hidden. The first manual run exposed a bug (the fetch script ignored `AFTERSHOCK_DB` and wrote to a throwaway file); fixed in commit 2f25dd3.
4. Remaining: the scheduled weekday run (22:30 UTC) has not fired yet; check the Actions tab after the first one. Turn on branch protection for `main` (anyone who can push can deploy and write to the database).

Open items and limits: Yahoo could still start blocking GitHub's servers (the scheduled fetch would fail loudly and nothing would deploy); the events still live in `backend/events.py` and move to Firestore in stage 3; the iShares holdings go into the private database (personal-use files, never exported publicly); pull-request preview deploys are not set up.

### Stage 2: verify content before launch (you, with my help)

- Done 2026-11-28 (you): all event dates, notes and source links verified and marked `checked`; price-data licensing risk accepted for the public site; the name "Aftershock" judged fine for now; the preview site looked good in a normal browser.
- Still open: stronger primary sources (central bank, FDIC, WHO, White House, HM Treasury) would improve the evidence; events have short notes but no longer summaries; `npm run dev` in a normal browser is unconfirmed.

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

### Stage 5: contributions (blocked on licensing)

Company contributions return only after the right to show iShares holdings publicly is settled, or another source with display rights is chosen. Until then the public site hides them. Other work here: holdings for the other 20 countries (you download the iShares files) and company HQ coordinates for map markers.

### Stage 6: v2 live mode (out of scope for now)

Streaming prices, ripple animation and contagion order. Needs a data source with display rights, a server and hosting that free tiers may not cover, and ideally local index data for market open times.

## Small open items

Not tied to a stage; pick up when convenient.

- The original brief aimed for 15 to 20 curated events (there are 8; stage 3 adds more over time) and for currency history alongside the ETFs (not downloaded).
- The "pts" label wraps in the narrow contributors list.
- SvelteKit 3 warns that the `alias` option in `vite.config.ts` is deprecated. Moving to package.json subpath imports (`#lib/...`) means renaming every `$lib` import.
- Refusal fallbacks for the explanation model are off. Current API guidance is to turn them on for Opus 5.5; they cost something only when a request is refused. Your call.

## Open risks

| Risk | Effect | Owner |
| --- | --- | --- |
| Yahoo endpoint is unofficial; free data tiers are non-commercial | Public display of prices may not be allowed | You decide; I can research alternatives |
| iShares files: personal use, no redistribution | Contributions stay hidden | You |
| US-listed ETFs trade in US hours | Asian and European timing can be a day off; the UI says so | Revisit with local index data in v2 |
| Small model quality unknown | May not replace Claude | Measured in stage 4 |
| AI-drafted events could be wrong | A false event or bad link reaches the site | Approval step and code checks; you review every draft |
| Firebase free limits (about 10 GB storage, 360 MB/day transfer) | A traffic spike could hit the daily cap | Watch after launch |

## Order at a glance

1. Stage 1 and 1b (static export, Firebase config, Firestore and the workflow are written; Firestore setup, the CI secret and the first deploy remain), with stage 2 (verification, done).
2. Stage 3 (AI-curated events), so the site keeps growing after launch.
3. Stage 4 (small model), after you read the first real explanations.
4. Stage 5 when licensing is settled.
5. Stage 6 later.
