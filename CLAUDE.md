# Aftershock: instructions for Claude Code

Read AFTERSHOCK_BRIEF.md first (product, design tokens, formulas, architecture, data sources). Open aftershock-mock.dc.html as the visual reference (a Claude Design canvas file: a spec to rebuild from, not code to ship).

## Status

- Done: backend/ data layer (SQLite schema, Yahoo chart provider, metrics, curated events), scripts/fetch_history.py, scripts/check_events.py, offline tests (python3 -m unittest discover -s tests, 9 passing).
- NOT yet verified: the real download. The previous session could not reach Yahoo from its sandbox. First task: run scripts/fetch_history.py, then scripts/check_events.py, and sanity-check the numbers against what actually happened (for example Aug 5 2024 should show Japan as the most unusual move; check volatility values are plausible, roughly 0.7 to 1.8 percent a day). Fix anything that is off. If Yahoo blocks or rate-limits, add another provider behind the same fetch_daily interface rather than hacking around it.
- Decisions made: front end is SvelteKit + TypeScript in web/; backend is a separate FastAPI service that SvelteKit proxies /api to; flat gray design with blue (rose) and red (fell), no orange; serif type only in the event list titles and the big event headline; US-listed country ETFs represent countries; v1 is the event explorer on daily history, live streaming is v2.
- Open items: name "Aftershock" has not been checked for domain or trademark conflicts; every event date and summary needs verifying against sources; free data tiers are non-commercial, so check licensing before any public launch.

## Next steps, in order

1. Verify the data download (above).
2. FastAPI server (backend/api.py or similar): endpoints for the event list with magnitude, per-event per-country reactions (moves, unusualness, daily trace series), and company contributors where available.
3. SvelteKit app in web/ built from the mock, using the real endpoints. Precompute the world-map SVG paths (world-atlas 110m countries, Natural Earth projection, 1000x520) and port the zoom-to-country with company markers.
4. Explain-the-move layer: attribution first, then headlines (Finnhub free tier), then AI text restricted to the evidence, with sources and a confidence label. Never state a cause the evidence does not support.
5. v2: live mode, ripple animation, contagion order.

## Conventions

Keep code simple and typed. Do not fabricate data or sources in the UI: placeholder text must be labeled. Do not commit unless asked. Ask before adding paid services.
