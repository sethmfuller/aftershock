# Aftershock: plan to a public site

Written for the product owner. It says what is built, what is planned, in what order, what blocks each stage, and who does what. Last updated 2026-11-28. For how the system works see [ARCHITECTURE.md](ARCHITECTURE.md); for endpoints see [API.md](API.md); for per-piece detail see [DESIGN.md](DESIGN.md).

## Goal

A public site, online and free to host, where anyone can explore how world events moved 23 countries' markets. The AI explanation text eventually comes from a small model you host, not a paid API.

Clarified decisions:

- "Live" means the site is online. It does not mean streaming prices. Streaming is v2 and out of scope for now.
- Company contributions are hidden from the first public release until licensing is settled.
- Hosting is free: Firebase Hosting free plan (Spark), which needs no payment method. Cloud Run needs billing, so no server is deployed.

## What is built today (v1, local only)

- Daily prices for 23 country ETFs, 2019 to now, in SQLite.
- Metrics: window moves, unusualness vs normal volatility, event magnitude, daily traces.
- Eight curated events with linked sources (all unverified).
- FastAPI server (3 read-only endpoints) and SvelteKit app (list, map, tiles, country panel).
- Holdings and contributions for Japan, Korea, Taiwan and the United States only.
- AI explanation pipeline with code checks. Built and tested with a fake client. Nothing generated yet.
- 33 offline tests; svelte-check clean.

## Stages

### Stage 1: static export and Firebase Hosting (approved, not started)

Goal: the history explorer online, with no server.

Work (me):

1. `scripts/export_static.py`: runs the API's calculations once per event and country and writes JSON files with the same shapes the API returns: `events.json`, `events/{id}.json`, `events/{id}/{code}.json`. Flag `--no-holdings` leaves out contributors, and the country panel shows a labelled "unavailable" state instead.
2. Front end: read `/data/*.json` instead of `/api/*` for the public build (a build-time switch; local dev keeps using the API).
3. `firebase.json` and `.firebaserc` for static hosting of the SvelteKit build plus the data files.
4. Update docs (API.md, DESIGN.md, ARCHITECTURE.md, README.md, CLAUDE.md) and add tests for the export.

Work (you):

1. Create a Google account/Firebase project (or tell me you have one) and choose the project id.
2. Install the Firebase CLI and log in; run `firebase deploy` yourself. I will not deploy for you.

Blockers: the Firebase project; licensing for public display of prices (Yahoo's endpoint is unofficial). Deploy only after you have decided you are comfortable with the price-data licensing.

### Stage 2: verify content before launch (you, with my help)

- Open every source link in `backend/events.py`, check title and date, and flip `checked` to true. Every source is currently `checked: False`. Stronger primary sources (central bank, FDIC, WHO, White House, HM Treasury) are missing.
- Verify every event date; write verified summaries.
- Check the name "Aftershock" for domain and trademark conflicts.
- Confirm the app in a normal browser (`npm run dev` showed a blank page in headless Brave only).

### Stage 3: explanations with a small local model (not started)

Goal: AI text without a paid API, generated offline and exported as static data.

Work (me): add a local-model option (Ollama on your Mac, 8 GB RAM) to `generate_explanations.py` using the same evidence packet and the same code checks. Run the same cases through Claude and the small model and compare how many pass the checks.

Work (you): first run the real Claude path for e1 JP KR TW with `ANTHROPIC_API_KEY` set in your own shell (never in a file), and read the results. Ask before any large paid run (about 184 calls for all events and countries).

Blocker: the small model must be measured against the output checks before it replaces Claude. If it fails too often, explanations stay Claude-generated offline or are left out of the public site.

### Stage 4: contributions (blocked on licensing)

Company contributions return only after the right to show iShares holdings publicly is settled, or another source with display rights is chosen. Until then the public site hides them. Other work here: holdings for the other 20 countries (you download the iShares files) and company HQ coordinates for map markers.

### Stage 5: v2 live mode (out of scope for now)

Streaming prices, ripple animation and contagion order. Needs a data source with display rights, a server and hosting that free tiers may not cover, and ideally local index data for market open times.

## Open risks

| Risk | Effect | Owner |
| --- | --- | --- |
| Yahoo endpoint is unofficial; free data tiers are non-commercial | Public display of prices may not be allowed | You decide; I can research alternatives |
| iShares files: personal use, no redistribution | Contributions stay hidden | You |
| US-listed ETFs trade in US hours | Asian and European timing can be a day off; the UI says so | Revisit with local index data in v2 |
| Small model quality unknown | May not replace Claude | Measured in stage 3 |
| Firebase free limits (about 10 GB storage, 360 MB/day transfer) | A traffic spike could hit the daily cap | Watch after launch |

## Order at a glance

1. Stage 1 (static export, Firebase config), in parallel with stage 2 (verification).
2. Stage 3 (small model), after you read the first real explanations.
3. Stage 4 when licensing is settled.
4. Stage 5 later.
