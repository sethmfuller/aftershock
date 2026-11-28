# Aftershock: instructions for Claude Code

Read AFTERSHOCK_BRIEF.md first (product, design tokens, formulas, architecture, data sources). Open aftershock-mock.dc.html as the visual reference (a Claude Design canvas file: a spec to rebuild from, not code to ship). README.md has the run commands. docs/ARCHITECTURE.md, docs/DESIGN.md and docs/API.md describe the system as built (see "Keeping documents current" below: update them whenever the code they describe changes).

## Status

- Done and verified: price download (23 ETFs, daily, 2019 to now, from Yahoo's chart endpoint); metrics (volatility 0.7 to 2.9 percent a day, plausible); curated events; FastAPI server (backend/api.py); SvelteKit app in web/ with the world map (Natural Earth, precomputed paths, zoom), tile view and three panes; holdings importer and contributions; curated source links; evidence-only explanation generator (checks reject invented numbers, including small ones with a unit, and reversed directions). 33 offline Python tests pass, svelte-check is clean.
- Built but has no data yet:
  - AI explanations: needs ANTHROPIC_API_KEY in the user's shell (never in a file). Nothing has been generated, and the real API call is untested (tests use a fake client). Run scripts/generate_explanations.py for e1 JP KR TW first and read the results before generating more. Fallbacks for refusals were not enabled. The request uses max_tokens 16000 and effort medium; a cut-off answer is rejected.
  - Contributors: only EWJ, EWY, EWT and SPY (US, from the iShares MSCI USA ETF file) have holdings loaded (iShares .xls files the user downloaded; scripts/import_holdings.py). Prices cover the top 10 holdings of each. Other countries show an empty state.
- Findings to keep in mind:
  - US-listed ETFs trade in US hours, so Asian and European reactions can land a day late or early. Aug 5 2024 shows Taiwan and Korea as most unusual, not Japan; Japan's contributions do not add up to the EWJ move because company moves use Tokyo closes. Decision: keep the numbers, state the caveat in the UI (done), revisit with local index data in v2.
  - The tariff event is dated 2025-04-03 (first trading day after the Apr 2 announcement).
  - Finnhub free news covers about a year and is US only, so it cannot cover these events; GDELT article search is limited to about 3 months. Headlines are therefore curated per event by hand.
- Decisions made: front end is SvelteKit 3 + TypeScript in web/ (config goes in vite.config.ts, with a `$lib` alias; SvelteKit 3 warns the alias option is deprecated, and moving to `#lib` subpath imports means renaming every import); backend is a separate FastAPI service that Vite proxies /api to; flat gray design with blue (rose) and red (fell), no orange; serif type only in the event list titles and the big event headline; US-listed country ETFs represent countries; v1 is the event explorer on daily history, live streaming is v2.
- Direction set by the user (after v1): the app should become a public, live site, hosted free on GCP or Firebase, with the AI part running on a small model the user hosts (not a paid API). Nothing of this is built yet. Blockers: (1) licensing for public display of price data and iShares holdings; (2) "live" needs a server, a streaming data source and non-trivial hosting, which free tiers may not cover; (3) a small local model must be measured against the output checks before it replaces Claude. Clarified by the user: "live" means the site is online (not streaming prices), so streaming stays v2 and is out of scope for now; for the first public release company contributions are hidden until licensing is settled. Staged plan: static export + Firebase Hosting for the history explorer, a local-model path for explanations, then live mode as v2 once a data source with display rights is chosen.
- Open items:
  - Every source in backend/events.py has `checked: False`: the URLs came from web search and nobody has opened them; some titles are rebuilt from URLs. A person must verify each link, title and date before launch. Stronger primary sources (central bank, FDIC, WHO, White House, HM Treasury) are still missing.
  - Every event date and summary needs verifying; events have short notes but no summaries.
  - Name "Aftershock" has not been checked for domain or trademark conflicts.
  - Licensing (now blocking the public launch): Yahoo's endpoint is unofficial; the iShares holdings files say personal, non-commercial use and no redistribution; free data tiers are non-commercial.
  - Company markers on the zoomed map are not built (no HQ coordinates or data source); the map says so.
  - `npm run dev` showed a blank page in headless Brave while the production build worked; confirm in a normal browser.
  - Layout nits: the "pts" label wraps in the narrow contributors list.
  - e7 and e8 are recent: their +1 week / +1 month windows fill in as days pass (re-run fetch_history.py and restart the API). Until then the UI shows n/a and disables those windows.

## Next steps, in order

The full plan to a public site (stages, blockers, who does what) is in docs/PLAN.md; keep it in step with this list.

0. Public release stage 1: static export (`scripts/export_static.py --no-holdings`), front end reading `/data/*.json`, Firebase Hosting config. Approved by the user; waiting on their Firebase project.

1. User generates the first explanations (see Status), reads them, and verifies the event sources. Fix the prompt or checks based on what comes back.
2. Load holdings for more countries (user downloads iShares files; start with the largest and the ones in events), then generate the rest of the explanations (about 184 paid calls for 8 events x 23 countries; get the user's go-ahead first).
3. Company markers on the zoomed map: needs HQ coordinates for the contributors.
4. Verify event dates and write verified summaries.
5. v2: live mode, ripple animation, contagion order (needs market open times and ideally local index data).

## Conventions

Keep code simple and typed. Do not fabricate data or sources in the UI: placeholder text must be labeled. Never state a cause the evidence does not support. Do not commit unless asked. Ask before adding paid services, and never put API keys in files or ask the user to paste them into chat. Do not scrape sites or work around access blocks (a Yahoo crumb workaround was blocked); use official downloads or documented APIs.

## Keeping documents current

Any change that alters behaviour, structure, data shapes, constants or limits must update the matching documents in the same piece of work, before reporting it done. Do not leave them for later.

- docs/API.md: any change to an endpoint, response field, status value, error or caching behaviour.
- docs/DESIGN.md: any change to a formula or constant, database table, parser, prompt or output check, component, colour scale, script or test file, and the limitations table.
- docs/ARCHITECTURE.md: any change to components, data flow, runtime topology, key decisions, security or known constraints.
- README.md: any change to run commands, setup or script usage.
- CLAUDE.md: Status, Open items and Next steps whenever they change (for example data loaded, a step finished, a new finding).
Check the docs against the code (read the code, or call the real endpoint) rather than from memory, and remove statements that are no longer true. If a change touches no documents, say so in one line when reporting it.
