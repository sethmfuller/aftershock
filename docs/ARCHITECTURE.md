# Aftershock: architecture

Written for engineers who need to understand how the system fits together before changing it. For per-piece detail see [DESIGN.md](DESIGN.md); for the HTTP endpoints see [API.md](API.md); for product intent see [../AFTERSHOCK_BRIEF.md](../AFTERSHOCK_BRIEF.md).

## 1. What the system does

Aftershock explains how world events moved markets country by country. For a curated list of events it shows:

- how far each of 23 countries' markets moved after the event, over four windows (event day, +1 day, +1 week, +1 month);
- how unusual that move was relative to the country's own normal volatility ("4.1x a normal swing");
- which companies contributed most to a country's move, where fund holdings are available;
- linked sources for the event, and a short evidence-restricted explanation, where one has been generated.

It is an **event explorer on daily history** (v1). Live streaming is v2 and is not built.

## 2. System context

```mermaid
flowchart LR
  subgraph External
    Y[Yahoo chart endpoint<br/>daily prices]
    I[iShares holdings files<br/>downloaded by a person]
    A[Anthropic API<br/>explanations]
  end

  subgraph Offline scripts
    F[fetch_history.py]
    H[import_holdings.py]
    G[generate_explanations.py]
  end

  DB[(Store<br/>SQLite file or Firestore)]

  subgraph Backend - FastAPI :8000
    API[api.py<br/>caching + routes]
    M[metrics.py]
    HO[holdings.py]
    E[explain.py]
    EV[events.py<br/>curated events + sources]
  end

  subgraph Frontend - SvelteKit :5173
    UI[Three-pane app<br/>list / event + map / country]
  end

  Y --> F --> DB
  I --> H --> DB
  A <--> G --> DB
  DB --> API
  API --- M
  API --- HO
  API --- E
  API --- EV
  UI -- "GET /api/* (Vite proxy)" --> API
```

Two principles shape everything:

1. **The browser never talks to a data vendor or to the AI model.** Ingest and generation run offline in scripts; the server serves stored, computed results. This keeps upstream request counts and API spend under our control and keeps keys out of the browser.
2. **Never state what the evidence does not support.** Missing data is an explicit `unavailable` state with a reason, not a placeholder. Generated text is checked in code and rejected if it fails.

## 3. Components

| Component | Where | Role |
| --- | --- | --- |
| Price ingest | `scripts/fetch_history.py`, `backend/providers.py` | Downloads daily OHLC and adjusted close for the 23 country ETFs into the store (the Firestore copy keeps only the adjusted close). Re-runnable; fetches only what is new. |
| Store | `backend/db.py`, `backend/firestore_store.py`, `data/aftershock.db` | Prices, holdings, cached explanations, fetch log. SQLite locally (tests, offline work); Firestore as the cloud copy that CI uses. |
| Metrics | `backend/metrics.py` | Pure functions: window moves, normal volatility, unusualness, event magnitude, daily traces. No I/O. |
| Curated content | `backend/events.py` | The eight events, their notes and their linked sources. Code, not database, so it is reviewed in version control. |
| Holdings and attribution | `backend/holdings.py`, `scripts/import_holdings.py` | Parses fund holdings files; computes contribution = weight x company move. |
| Explanations | `backend/explain.py`, `scripts/generate_explanations.py` | Builds an evidence packet, calls the model once per country and event, validates the answer, caches it. |
| API | `backend/api.py` | FastAPI read-only JSON endpoints; computes per-event results once and caches them. |
| Web app | `web/` | SvelteKit + TypeScript single-page app. Renders list, map, tiles and panels. |
| Map data | `web/scripts/build_map.mjs` -> `web/src/lib/geo.json` | Precomputed SVG paths from world-atlas 110m, Natural Earth projection. |

## 4. Data flow

**Ingest (offline, occasional)**

1. `fetch_history.py` requests each ETF's daily history from Yahoo and upserts rows into `prices`.
2. A person downloads an iShares holdings file; `import_holdings.py` stores it in `holdings` and (with `--fetch-prices`) fetches the top holdings' own price histories into the same `prices` table, keyed by Yahoo symbol such as `7203.T`.
3. `generate_explanations.py` builds the evidence for chosen (event, country) pairs, calls the model, checks the answer, and stores it in `explanations`.

**Serve (online, per request)**

1. On first use of an event, `api._compute` loads the price series (cached in memory for the process lifetime), computes each country's volatility, moves, unusualness and traces, the event magnitude and the world trace, and caches the result.
2. `GET /api/events` and `GET /api/events/{id}` return those cached results. `GET /api/events/{id}/countries/{code}` adds contributors (from cached holdings data) and the explanation (read from the store on each request and compared against a hash of the current evidence).

**Render (browser)**

1. The page fetches the event list, then the first event's detail, then the selected country's detail.
2. All view state (event, window, measure mode, map or tiles, selected country, zoom) lives in the page component; every pane is a pure function of that state plus the fetched data.

## 5. Runtime topology

Development runs two processes:

| Process | Command | Port |
| --- | --- | --- |
| API | `.venv/bin/uvicorn backend.api:app --port 8000` | 8000 |
| Web | `cd web && npm run dev` | 5173, proxies `/api` to 8000 |

The web app is built as a static site (`adapter-static`, SPA fallback), so in production it can be served from any static host with `/api` routed to the FastAPI service. 

Public site (no server): `scripts/export_static.py` writes the API's responses to `web/static/data/*.json`, `npm run build:public` builds the front end in static mode to read those files, and `firebase.json` serves `web/build` on Firebase Hosting (SPA rewrite to `index.html`). `.firebaserc` names the Firebase project (`aftershock-8ada2`). Nothing is deployed by the scripts; the owner runs `firebase deploy`. Data changes reach the site only by re-exporting, rebuilding and redeploying.

Automated deploy: `.github/workflows/deploy.yml` runs on every push to `main` (except docs), on weekdays at 22:30 UTC, and on demand. It runs the tests and type check, authenticates to Google Cloud with the `GCP_SERVICE_ACCOUNT` secret, fetches new prices into Firestore (scheduled and on-demand runs only), exports from Firestore with `--no-holdings`, fails if any exported file contains `by_window`, builds, and deploys Hosting and the Firestore rules. The data therefore lives in Firestore and the code in git; the owner's computer is needed only to import holdings, run the migration, and review.

The API uses in-process `lru_cache` for computed events, price series and holdings. That is correct for a single process and a read-mostly database, with these consequences:

- After importing holdings or changing prices, **restart the API**.
- Explanations are the exception: they are read from the store per request, so newly generated ones appear without a restart.

## 6. Key decisions and why

| Decision | Reason |
| --- | --- |
| US-listed ETFs represent countries | Free daily history that works for all 23 countries from one provider. Trade-off: US trading hours blur Asian and European timing (see section 8). |
| Separate FastAPI service, SvelteKit front end | Matches the brief; keeps data, computation and secrets server-side; the front end can later add a WebSocket without redesign. |
| SQLite locally, Firestore in the cloud | SQLite: one writer, no setup, fast tests. Firestore: free on the Spark plan with no payment method, reachable from GitHub Actions, so deploys do not depend on the owner's computer. Both sit behind `db.py`. |
| Public site is static JSON | No server to host or pay for; data changes reach the site by re-exporting and redeploying (a GitHub Actions workflow). |
| Metrics as pure functions | Easy to unit test with synthetic series; no network in tests. |
| Offline generation of explanations | Predictable cost, reviewable output, no model calls in the request path. |
| Curated events and sources in code | Small list, needs human verification, benefits from review and history. |
| Precomputed map paths | No client-side geo libraries or topology download; the map is a static JSON file. |
| Provider interface (`fetch_daily`) | Lets another price source be added without touching callers. |

## 7. Security and secrets

- The API is read-only (GET only) and unauthenticated. CORS allows only `http://localhost:5173`; change it before deploying.
- `ANTHROPIC_API_KEY` is read from the environment by the generation script only. The server never reads it and no key belongs in the repository.
- No user input reaches SQL except path parameters, which are used only to look up fixed lists or as bound query parameters.
- Third-party data is stored in the owner's private Firestore database and a local file; nothing from users is stored. `firestore.rules` denies all client access.
- CI uses one service account stored in the GitHub secret `GCP_SERVICE_ACCOUNT` (roles: Firebase Hosting Admin, Cloud Datastore User, plus what `firebase deploy` needs for rules). The key is never in the repository or in chat; it expires 2028-11-27, so rotate it before then. Anyone who can push to `main` or edit workflows can use it, so protect the branch.

## 8. Known constraints

- **Timing.** ETFs trade in US hours, so an Asian market's reaction can appear a day late or early. Example: on 2024-08-05 Taiwan and Korea show the most unusual moves; Japan's ETF had already fallen the days before. The UI states this. A real fix needs local index data (v2).
- **Attribution does not sum to the ETF move.** Company moves use home-exchange closes in local currency; the ETF is in US dollars and trades in US hours. The UI states this.
- **Licensing.** Yahoo's endpoint is unofficial. The iShares files are marked for personal, non-commercial use and must not be redistributed. Free data tiers are non-commercial. All must be resolved before any public launch.
- **Coverage.** Holdings are loaded for three of 23 countries (Japan, Korea, Taiwan), top 10 holdings each. Explanations have not been generated yet.
- **Events.** Eight events; dates, notes and source links verified by the owner on 2026-11-28. Any new source is marked unchecked until a person verifies it.

## 9. Testing and quality gates

| Layer | How |
| --- | --- |
| Backend logic | `python -m unittest discover -s tests` (41 offline tests: metrics, provider parsing, API and static export with a synthetic database, the Firestore store with a fake client, holdings parsing, explanation checks with a fake model client). |
| Front end | `cd web && npm run check` (svelte-check, TypeScript strict) and `npm run build`. |
| Data sanity | `scripts/check_events.py` prints each event's reaction table for comparison with what actually happened. |

There are no browser end-to-end tests; the UI was checked by screenshot against the real API.

## 10. Where it can grow

- **v2 live mode:** a WebSocket ingest worker and a fan-out endpoint; replay feed for off-hours development.
- **Better timing:** local-market index data behind the same provider interface; contagion order from market open times.
- **More attribution:** holdings for the other 20 countries; company HQ coordinates for map markers.
- **Explanations:** article text (not only titles) as evidence, once licensing is settled; fallbacks for model refusals.
- **Operations:** deployment config, a scheduler for `fetch_history.py`, a configurable CORS origin.
