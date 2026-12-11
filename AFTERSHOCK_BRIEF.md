# Aftershock: project brief for Claude Code

Name: Aftershock Earth, domain aftershock.earth (renamed from "Aftershock" because aftershock.com is taken).
Owner: Seth. Goal: a bold, modern web dashboard that explains how world events move markets country by country.

## Core idea: "Explain the move"

Audience: people interested in the global economy, trends and how major events affect countries.
Different from existing country heat maps (Trading Economics, TradingView, Barchart): we explain WHY a market moved, replay events, and measure how unusual a move is.

Three-pane layout:

- Left: clickable list of world events (editorial serif titles, mini seismograph trace, magnitude badge).
- Center: event headline + KPIs, world trace, time-window buttons (Event day, +1 day, +1 week, +1 month), map (world map or tile grid), measure toggle (Vs normal / % move).
- Right: selected country detail: move, "how unusual" gauge, reaction over time, why it moved (AI text with confidence label), biggest contributors, sources.
Clicking a country zooms the map and shows company markers (approximate HQ).

## Design

The look was reworked on 2026-12-10 (the owner asked for a complete revamp). docs/DESIGN.md section 11 is the reference now; aftershock-mock.dc.html shows the earlier flat gray design and is kept only as history.

- Deep ink base: background #06080C, inset boxes #0A0D13, panels #0E121A, neutral data step #2A3140.
- Text #F4F6FA, muted #8A91A0.
- Fell: red ramp #2A3140 > #74202E > #AD2A3A > #E23B4C > #FF5A6E. Rose: blue ramp #2A3140 > #1D3F80 > #2459CC > #3277F5 > #62A0FF. No orange.
- Type: Geist (interface), Geist Mono (labels, numbers), Instrument Serif ONLY for event titles in the left panel and the big event headline (and the word "Earth" in the wordmark).
- Seismograph motif: trace lines, magnitude dials. The world trace is also the replay control. The map ripple and pane shake were removed on 2026-12-01 at the owner's request; do not bring them back unasked.

## Key computations (the mock fakes these; build them for real)

1. Move: percent change of each country's US-listed ETF from the close before the event to each window.
2. Unusualness: move / (country's typical daily volatility x sqrt(days in window)). Shown as "5.5x a normal swing". Typical volatility from trailing ~1 year of daily returns of that ETF.
3. Event magnitude: 3.6 + 1.5 x (mean |unusualness| across all countries on event day), capped at 9.9. Levels: <5 Minor, <6 Moderate, <7 Strong, <8 Major, 8+ Great. Calibrate against real data.
4. Seismograph traces: signed unusualness per day from about 10 days before to 30 days after the event. World trace = mean absolute value across countries. (The mock draws decorative noise, not real values.)
5. Contributors: company contribution = index weight x company move. Fall back to market cap if ETF holdings weights are unavailable on a free source.
6. Later: contagion order (which markets fell first, using market open times), recovery time, currency and bond context, event comparison.

## Countries (23), represented by US-listed ETFs

US SPY, CA EWC, MX EWW, BR EWZ, GB EWU, FR EWQ, ES EWP, NL EWN, DE EWG, CH EWL, IT EWI, SE EWD, TR TUR, IL EIS, SA KSA, ZA EZA, IN INDA, CN FXI, KR EWY, JP EWJ, TW EWT, ID EIDO, AU EWA.
Company drill-down via ADRs on free tiers (many countries have few; show an honest empty state).

## Architecture

Own server that ingests third-party data, stores and serves it, so upstream request counts stay under our control.

- Ingest workers: REST polling for history; WebSocket for ~50 priority symbols in live mode (v2).
- Normalizer, then store: latest prices in memory (or Redis), history in SQLite.
- API: FastAPI serving history, events and computed metrics; own WebSocket fan-out to browsers in v2.
- Rate-limit budget scheduler; swappable provider adapters; replay feed for off-hours development.
- Front end: SvelteKit (TypeScript) in web/, talking to the FastAPI server over REST (and WebSocket in v2). Start with the real map from world-atlas 110m (Natural Earth projection, precompute the SVG paths), later WebGL.

## Explain-the-move pipeline

Detect unusual moves (relative to the country's own volatility), attribute contribution (weight x move), gather headlines (Finnhub free tier has about a year of company news), have an AI write 2-3 sentences using ONLY that evidence, with linked sources and a label (likely cause / possible cause / no clear cause). Cache per event. Never state a cause the evidence does not support.

## Data sources (verified by web research; limits can change)

- v1: daily history. yfinance (unofficial, undocumented, ToS risk if published) is fine for personal use; consider Stooq or FMP/Alpha Vantage free tiers as backups. Works on weekends.
- Finnhub free: about 60 calls/min, US only, personal/non-commercial; WebSocket limit and delay unconfirmed from official docs.
- Alpaca free: IEX-only, 30 WebSocket symbols. Twelve Data free: 800 req/day, WebSocket on paid plans. FMP free: 250/day, EOD, US only. Alpha Vantage free: 25/day.
- Kalshi: not useful for global stock data (WebSocket needs API key auth; its stock perps are US-only).
- Licensing: free tiers are generally non-commercial; re-serving data to the public from our own server may count as redistribution. Check terms before launch.

## Build order

The plan, including build order, lives in docs/PLAN.md only.

## Known mock limitations

Placeholder numbers; tile map and world map zoom use the largest polygon only (Hokkaido cut off); company labels can overlap; normal-volatility values are guesses; only one hand-written explanation (Japan, Aug 5 2024).
Events in the mock: Aug 5 2024 yen sell-off, Apr 2 2025 US tariffs, Sep 23 2022 UK mini-budget, Feb 24 2022 Russia invades Ukraine, Mar 11 2020 WHO pandemic, Mar 10 2023 SVB closed. Verify dates and facts before publishing.
