# Aftershock Earth: design

Written for engineers changing or extending a specific piece of the system. It describes each piece in detail: what it does, how, the exact constants and formulas, and its limits. For how the pieces fit together see [ARCHITECTURE.md](ARCHITECTURE.md); for endpoints see [API.md](API.md).

Contents: 1 Countries and symbols · 2 Price providers · 3 Storage · 4 Metrics · 5 Events and sources · 6 Holdings and attribution · 7 Explanations · 8 API layer · 9 Scripts · 10 Front end · 11 Visual design · 12 Testing · 13 Limitations by piece

---

## 1. Countries and symbols

File: `backend/symbols.py`.

`COUNTRIES` is a list of `(code, name, etf)` for 23 countries, each represented by a US-listed ETF: US SPY, CA EWC, MX EWW, BR EWZ, GB EWU, FR EWQ, ES EWP, NL EWN, DE EWG, CH EWL, IT EWI, SE EWD, TR TUR, IL EIS, SA KSA, ZA EZA, IN INDA, CN FXI, KR EWY, JP EWJ, TW EWT, ID EIDO, AU EWA. `ETF_BY_COUNTRY` and `ALL_ETFS` are derived.

`CURRENCIES` maps each country except the US to `(ISO code, Yahoo symbol, inverted)`: 17 currencies on 18 pairs (France, Spain, the Netherlands, Germany and Italy share `EURUSD=X`; GBP and AUD are `GBPUSD=X` and `AUDUSD=X`; the rest are Yahoo's `XXX=X`, quoted as local units per dollar, so `inverted` is true and the API flips them to dollars per unit). `CURRENCY_SYMBOLS` is the de-duplicated, sorted list of pairs; `fetch_history.py` fetches it with `ALL_ETFS`. Saudi Arabia's riyal is pegged, so its line is nearly flat.

Design note: the ETF is the unit of analysis because one provider gives consistent daily history for all countries. The cost is that ETFs trade in US hours (see section 13).

## 2. Price providers

File: `backend/providers.py`.

**Interface.** A provider has a `name` and `fetch_daily(symbol, start, end) -> list[dict]`. Each dict has `date` (YYYY-MM-DD, exchange-local trading day), `open`, `high`, `low`, `close`, `adj_close`, `volume`. A second provider can be added without touching callers.

**`YahooChartProvider`.** Uses `https://query1.finance.yahoo.com/v8/finance/chart/{symbol}` with `interval=1d` and `events=div,splits`.

- `period2` is `end + 1 day` so the end date is included.
- Retries up to 3 times with a backoff of `2s x attempt` on HTTP 429, 500, 502, 503, 504 and on connection errors, timeouts and bad JSON. Other HTTP errors fail immediately. Failure raises `ProviderError`.
- `parse` skips rows whose close is null (non-trading rows) and converts each timestamp to the exchange-local date using `meta.gmtoffset`. Adjusted close comes from `indicators.adjclose`.
- Currency pairs (`meta.instrumentType == "CURRENCY"`) are different: bars start at midnight London time, stamped in UTC (23:00 the day before in summer, 00:00 in winter) with a reported offset of 0, so the stamp's date can be a day early (Monday's yen bar came back dated Sunday). For these the date is `stamp + 2 hours`, which lands both seasons on the bar's own day, and weekend-dated rows are dropped (the newest row can be a live weekend quote, not a close). Checked on 2024-08-05: the yen's low of 141.7 lands on that Monday.

Limits: the endpoint is undocumented, has no SLA, and its terms may not permit republishing. It is for development; replace it before a public launch.

## 3. Storage

Files: `backend/db.py`, `backend/firestore_store.py`. Two stores with the same methods; `db.connect(target)` returns one and the `db` module functions (`upsert_prices`, `closes`, ...) delegate to it. The target is a SQLite file path or `:memory:` (default `data/aftershock.db`), or `firestore://PROJECT_ID` for the cloud database. `db.default_target()` is the default everywhere (the API, the export, the explanation script and the `--db` option of the other scripts): the `AFTERSHOCK_DB` environment variable, else the local file. `migrate_to_firestore.py --source` is the exception and always defaults to the local file. (A script that ignored the variable once let CI fetch into a throwaway local file instead of Firestore.) Tests and offline work use SQLite; the cloud copy (Firestore, project `aftershock-8ada2`) is what CI reads and writes.

### SQLite tables

| Table | Key | Columns and purpose |
| --- | --- | --- |
| `prices` | (symbol, date) | `open, high, low, close, adj_close, volume`. Holds both country ETFs (symbol `EWJ`) and company stocks (symbol `7203.T`). Returns use `adj_close`. |
| `holdings` | (etf, as_of, ticker) | One set of rows per fund and report date, so every quarter is kept. `name, weight` (percent of fund), `exchange, yahoo_symbol, source`, and `as_of` (the report date; '' when unknown, returned as null). `yahoo_symbol` is NULL when no price symbol is known. For N-PORT holdings `ticker` is the ISIN and `exchange` is the matched OpenFIGI exchange code. A database made before reports were kept per date is rebuilt in place on first open (old rows keep their date). |
| `explanations` | (event_id, country) | `input_hash, model, status` (`ok` or `rejected`), `label, text, cited_sources` (JSON list), `problems` (JSON list), `created_at`. One row per event and country; regenerating replaces it. |
| `fetch_log` | none | One row per fetch attempt: symbol, time, provider, rows, status, detail. |

### Firestore collections

| Collection and document | Contents |
| --- | --- |
| `prices/{symbol}` | `dates` (sorted YYYY-MM-DD) and `adj_close`, parallel arrays. One document per symbol, about 66 KB for 1,988 days against the 1 MiB limit (decades of headroom). Only `adj_close` is kept; the other price columns are not used anywhere. Not one document per day: 122,000 rows would exceed the free read quota (50,000 a day) on every export. |
| `holding_reports/{etf}_{as_of}` | `etf`, `as_of`, `rows`: one document per fund and report date, rows with the same fields as the SQLite table plus `etf`. The older `holdings/{etf}` collection (one latest report per fund) is no longer read or written and can be deleted. |
| `explanations/{event}_{country}` | The same fields as the SQLite table; `cited_sources` and `problems` are JSON strings so the API code is identical for both stores. |
| `fetch_log/{timestamp}_{symbol}` | One document per fetch attempt. |

`firestore.rules` denies every browser and app client; only code with a service account or application-default credentials (which bypass the rules) can read or write. The browser never talks to Firestore.

Helpers (both stores): `upsert_prices`, `last_date`, `closes` (sorted `(date, adj_close)` with nulls dropped), `symbols`, `log_fetch`, `save_holdings(etf, as_of, rows)` (replaces one report, keeps the other dates), `replace_holdings` (replaces every report of one ETF; used by the private iShares importer), `holdings(etf, limit, as_of)` (one report by descending weight; the latest when `as_of` is omitted), `holdings_dates`, `holdings_reports` (every report of a fund in one read), `holdings_etfs`, `save_explanation` (keeps a given `created_at`, used by the migration), `get_explanation`, `all_explanations`.

## 4. Metrics

File: `backend/metrics.py`. Pure functions over sorted lists of `(date, adj_close)`; no I/O, so they are tested with synthetic data.

**Constants.** `WINDOW_OFFSETS = (1, 2, 6, 22)` and `WINDOW_LABELS = ("Event day", "+1 day", "+1 week", "+1 month")`. `VOL_LOOKBACK = 252` trading days.

**Window moves** (`window_moves`). Let `i0` be the index of the last close strictly before the event date. For each offset `k`, the move is `(close[i0 + k] / close[i0] - 1) x 100`, or `None` if the series does not reach that far. So "event day" is the first close on or after the event date compared with the close before it.

**Normal volatility** (`typical_daily_vol`). The sample standard deviation (n-1) of daily percent returns over the last 252 returns dated before the event date. Returns `None` with fewer than 60 returns.

**Currency moves** (`api._currency`). For each country except the US, the currency's move against the dollar over the same dates as the fund's four windows: `window_dates` on the ETF series gives the base date and the end dates, and `move_between` measures the pair over them, allowing the last earlier close up to `FX_END_SLACK_DAYS = 3` days back if a daily bar is missing. Series are dollars per unit of local currency (inverted pairs are flipped), so a rise means the currency strengthened. Its own normal swing (`typical_daily_vol` of the pair) gives a `z` the same way as for funds. Currency is added to the country response only, not to the event response or the explanation evidence, so the stored explanations' hashes are unchanged. Examples: yen +2.5% on 2024-08-05 (4.5x its normal swing); the lira -3.6% by the day after the Imamoglu detention.

**Unusualness** (`unusualness`). `z = move / (vol x sqrt(k))`, where `k` is the window's trading-day offset (1, 2, 6, 22). Shown as "4.1x a normal swing"; sign is kept. Scaling by `sqrt(k)` assumes independent daily moves, which is a simplification for the longer windows.

**Event magnitude** (`event_magnitude`). `min(9.9, 3.6 + 1.5 x mean(|z_event_day|))` over all countries with a value. `magnitude_label`: below 5 Minor, below 6 Moderate, below 7 Strong, below 8 Major, otherwise Great. Observed values for the first six events: 4.6 to 9.8, with COVID at 9.8, close to the cap; e7 is 5.7 and e8 is 6.8.

**Daily trace** (`daily_trace(series, event_date, vol, before=10, after=30)`). For each trading day from 10 before to 30 after the event (41 points), returns `offset` (0 is the event day), `date`, `z` (that day's return divided by `vol`, signed) and `cum` (percent move since the pre-event close; 0 before the event). Returns an empty list if the event is outside the data.

**World trace** (`world_trace`). Mean of `|z|` per offset across countries. This is an envelope (always positive); the UI mirrors it around the centre line.

`country_reaction` bundles `vol`, `moves` and `z` for one country and event.

## 5. Events and sources

File: `backend/events.py`.

`EVENTS` is a list of dicts: `id`, `date` (first trading day the market could react, US calendar), `cat` (Markets, Policy or Shocks), `title`, and optional `note`. Current events: e1 2024-08-05 yen sell-off; e2 2025-04-03 US tariffs (announced after the close on 2025-04-02); e3 2022-09-23 UK mini-budget; e4 2022-02-24 Russia invades Ukraine; e5 2020-03-11 WHO calls COVID-19 a pandemic; e6 2023-03-10 SVB closed; e7 2026-11-19 Anthropic shares begin trading on Nasdaq (priced 2026-11-18; the note says the numbers do not show the listing caused the moves); e8 2026-11-23 Nvidia reinstates Jensen Huang as CEO (first trading day after the Nov 12 resignation reversal, Nvidia up about 31% that day; the note also says it is partly a rebound from the fall on 11-20, SPY about -3.6% and EWT about -10.9%); e9 2023-10-09 Hamas attacks Israel (attack on Saturday 10-07; Israel's US-listed ETF first trades Monday); e10 2025-03-19 Turkey detains Istanbul's mayor; e11 2021-07-26 China's tutoring crackdown (first trading day after the weekend ban); e12 2026-11-05 tech sell-off that CNN put at $2.5 trillion (magnitude 6.6, Strong; CNBC links it to data center construction worries; Taiwan -5.6x, US -5.4x, Japan -4.5x, Korea -3.7x on the day); e13 2026-11-20 AI sell-off deepens (magnitude 6.5, Strong; Taiwan -4.7x, US -4.2x; few articles cover that exact day; the day before the Nvidia rebound in e8). e12 and e13 were added 2026-11-29 and are NOT yet verified by the owner (sources unchecked). e9 to e11 were added 2026-11-29 as single-country shocks: Israel -5.3x on the day and still -3.2x after a week, Turkey -8.5x then -5.7x, -3.7x, China -3.9x then -4.3x.

`SOURCES` maps an event id to a list of `src(outlet, title, url, date=None)` entries, each with a `checked` flag (`src(..., checked=False)` by default; all current sources are `checked=True`).

Rules for sources:

- URLs came from web search. The owner opened and verified all current sources on 2026-11-28, so they are `checked=True`. A new source stays `False` until a person has verified it; the UI shows "not yet checked" for those.
- `date` is set only when the URL or search result stated it.
- Sources are event-level, not country-specific.

Why these are in code and not the database: the list is small, needs human review, and benefits from version control.

## 6. Holdings and attribution

Files: `backend/nport.py`, `backend/figi.py`, `scripts/import_nport.py` (the source of the public holdings); `backend/holdings.py` and `scripts/import_holdings.py` (the older importer for fund-provider CSV or iShares `.xls` downloads, private use only; see the licensing note below).

**Source: SEC Form N-PORT.** The SEC publishes quarterly ZIPs of tab-separated tables (https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets). They are public information that "may be copied or further distributed" without permission (https://www.sec.gov/about/privacy-information; the SEC asks for citation, which the panel gives through the stored `source`). The SEC blocks scripted downloads, so a person downloads the ZIP in a browser; `nport.read_holdings` reads the ZIP or the extracted folder. Tables used: `SUBMISSION` (report and filing dates), `FUND_REPORTED_INFO` (series id and name), `FUND_REPORTED_HOLDING` and `IDENTIFIERS`.

- `nport.FUNDS` maps each of the 23 ETFs to its EDGAR series id (looked up in the 2026 Q3 file), a fund name and its home OpenFIGI exchange codes. SPY is a unit investment trust and does not file N-PORT, so the United States uses the iShares Core S&P 500 ETF (same index); the stored `source` says so.
- For each fund the filing with the latest report date is used; ties go to the latest filing date (an amendment wins). Only long common-stock lines are kept (`ASSET_CAT` `EC`, `PAYOFF_PROFILE` `Long`); cash, derivatives and other lines are dropped. Lines with the same ISIN are added together. Weight is `PERCENTAGE`, the percent of the fund's net assets. A row's id is its ISIN (CUSIP, then name, if there is no ISIN).
- Stored as `holdings` rows: `ticker` is the ISIN (N-PORT's own identifier; the ticker column is empty for these funds), `exchange` is the OpenFIGI exchange code that was matched, `as_of` is the report date, and `source` reads "SEC Form N-PORT, <fund>, filed <date> (accession <number>)".

**Symbol mapping (`figi.py`).** N-PORT has no exchange field and no tickers here, so OpenFIGI's free mapping API turns an ISIN into listings (https://www.openfigi.com/api/documentation; no key, 25 requests a minute, 10 ISINs per request). One ISIN has many listings, so `pick_listing` takes a listing on the fund's home exchange (common stock first, then preference shares, which is all Brazil's large banks and Petrobras offer). `yahoo_symbol(ticker, exchange)` adds the Yahoo suffix (Tokyo `.T`, Korea `.KS` or `.KQ`, Taiwan `.TW`, Hong Kong `.HK` with the ticker zero-padded to four digits, and so on; the table is `YAHOO_SUFFIX`), removes a trailing `/` or `*`, and turns `/` into `-`. Nothing is guessed: no home listing means no symbol. OpenFIGI's Taiwan code is the long string `TT (Taiwan Stock Exchange)`. FIGI identifiers are public domain; the descriptive fields (ticker, name) are not clearly covered by the terms, so they are used only to build price symbols and are never shown.

**Pipeline (`import_nport.py DATASET...`).** Takes one or more data sets. `nport.read_reports` returns every report of each fund in a data set (normally one per fund; two reports with the same date resolve to the later filing, so an amendment wins), and `collect` merges the data sets the same way. The top N (default 10) holdings of each report by weight are mapped through OpenFIGI (each ISIN once across all reports), and with `--fetch-prices` each mapped company's daily history is fetched through `YahooChartProvider`. If a symbol has no prices, `figi.alternatives` is tried (Swedish share classes: `VOLVB.ST` becomes `VOLV-B.ST`), and a symbol that still has none is not stored as the holding's symbol, so stored symbols always have data (companies that were later delisted or acquired often end up without one). Each report is then saved with `save_holdings`: re-importing replaces the same dates and keeps the others, so quarters can be loaded in any order or added later. Holdings below the top N keep their weight and have no symbol. `--dry-run` reads and maps and writes nothing. Daily refresh: `fetch_history.py --with-holdings` also refreshes the companies in each fund's latest report only; companies that appear only in older reports keep the history already stored.

**Result on the 29 data sets 2019 Q4 to 2026 Q3** (2026-11-29): 623 reports (23 funds, 27 to 28 each, report dates 2019-09-30 to 2026-07-31; 385 symbols in the store). Earlier figures from the 11 newest data sets: 336 ISINs mapped, 292 of 312 company symbols priced; the older data sets added symbols, and some (delisted or non-US) returned Yahoo 404s and have no prices. Older reports cover somewhat less of each fund than the newest because some companies were later delisted or acquired; the newest reports have the gaps listed below.

**Result on the 2026 Q3 data set alone** (report dates 2026-05-31 to 2026-07-31): 223 symbols mapped, 194 have prices. 19 of 23 funds have prices for 8 to 10 of their top 10 holdings (28% to 74% of the fund). Gaps: India 2 of 10 (Yahoo's NSE tickers differ from OpenFIGI's, for example AXISBANK against AXSB) and Saudi Arabia 0 of 10 (Yahoo uses numeric codes); a few companies listed only in the US (Spotify, Nu Holdings, Nebius, AerCap, Check Point) and Mexican local identifiers (Cemex, Prologis Property Mexico) have no home listing.

**Which weights an event uses** (`holdings.pick_report(dates, event_date)`, called by `api._contributors`). The latest stored report dated on or before the event, so contributions use what the fund held when the event happened (funds report quarterly, so the report is up to about a quarter older than the event). If every stored report is dated after the event, the earliest is used and the panel says how long after the event it is; a report of unknown date is used only when it is the only one. The `detail` text states the report date and the gap (`holdings.gap_text`: days, months or years), and `as_of`, `source` and `covered_weight` describe the report that was used.

**Contribution** (`holdings.contributors(holdings, series_by_symbol, etf_series, event_date, window, top=5)`). For each holding that has price history: `move` is the company's move over the same dates as the fund's window, and `contribution = weight x move / 100`, in percentage points of the fund. The dates come from the fund's own series (`metrics.window_dates`: the last fund close before the event, and the fund's close `k` trading days later). The company's start price is its last close on or before the start date (at most 10 days old, `MAX_BASE_AGE_DAYS`). The end price must be a close on the end date for the event day and +1 day windows, so a company whose market was closed that day (a local holiday) has no move for that window and is left out; for the +1 week and +1 month windows it may use its last close up to 5 days earlier (`LONG_WINDOW_END_SLACK_DAYS`), so one closed day does not empty the window (`metrics.move_between`). Before 2026-11-29 the move was measured to the company's own next close, which stretched it over several days across a holiday (on e2 the Taiwan companies covered 2025-04-02 to 04-07). Holdings without prices are left out, never estimated. Sorted by `|contribution|`, top five returned. `covered_weight` is the weight of holdings that have prices, and the panel shows it. A window can have no contributors; the panel then says there is no company price data for that window.

**Why the numbers do not sum to the ETF move.** The caveat string shown in the UI and API: company moves use home-exchange closes, which can be offset by a day from the US-listed ETF; weights come from the quarterly SEC filing, not the event date (the newest are a few months old); local-currency moves are not converted to dollars. Example: for EWJ on 2024-08-05 the top five sum to about -2.8 points while the ETF moved -1.9%; Korea sums to -6.2 against -5.4%.

**Older importer (private use only).** `parse_holdings_csv` reads an iShares CSV or `.xls` (SpreadsheetML, plain XML), and `yahoo_symbol(ticker, exchange)` in `holdings.py` maps an exchange name to a Yahoo suffix. iShares terms allow personal use only, not public reuse (https://www.blackrock.com/corporate/compliance/terms-and-conditions), so data loaded this way must never be exported publicly. The deploy workflow fails if any exported holding cites a source other than SEC Form N-PORT.

## 7. Explanations

File: `backend/explain.py`; script `scripts/generate_explanations.py`.

**Purpose.** Write 2 to 3 sentences on why one country moved on one event, using only the evidence, with a confidence label. Nothing is generated at request time.

**Evidence packet** (`build_evidence`). A JSON object and the only thing the model sees: the event title, date and note; country name and fund; window (event day); `move_percent`; `times_normal_daily_swing`; `typical_daily_swing_percent`; the top contributors (name, weight, company move, contribution) with their caveat; the event's sources as `index, outlet, title, date` (titles only, the articles are not read); and the method note about US hours.

**Prompt rules** (`SYSTEM`). Use only the evidence; every number must appear in it; no outside facts; label as `likely cause` only if a cited source title directly names the driver, `possible cause` if consistent but not established, else `no clear cause` and say so; do not claim contributions add up to the ETF move; two to three plain sentences; no hype, advice or predictions; cite the source indices relied on.

**Request.** `client.messages.create` with model `claude-opus-5-5` by default (`--model` overrides), `max_tokens=16000` (`MAX_TOKENS`; Opus 5.5 always thinks and thinking counts toward the limit), the system prompt, one user message holding the evidence, and `output_config` with `effort: "medium"` (`EFFORT`, set explicitly) and `format` set to a JSON schema: `label` (enum of the three labels), `text`, `cited_sources` (list of integers). Sampling parameters are not set.

**Checks** (`validate`). The answer is accepted only if all of these hold, otherwise it is stored as `rejected` and never shown:

- the label is one of the three;
- the text is not empty;
- every cited index is an integer within the source list;
- a `likely cause` or `possible cause` label cites at least one source, and `no clear cause` cites none;
- every number in the text appears in the evidence within 0.05. Exempt: years, month-name dates such as "Aug 5" (but not "Aug 5.3"), and whole numbers up to 31 that are not followed by a unit. A number followed by `%`, percent, points, pts, x or times is always checked, however small. The allowed set leaves out source index numbers and the digits of ISO dates in the evidence;
- direction: a number that matches a signed evidence value (the move, times normal swing, a company move or contribution) and no unsigned one (normal swing, fund weight) must not contradict its sign. The sign claimed is a `+` or `-` directly before the number, otherwise the nearest up or down word (rose, gained, fell, dropped, lower and so on) within the 8 words before it in the same sentence. No direction word means no claim.
A refusal (`stop_reason == "refusal"`), a cut-off answer (`stop_reason == "max_tokens"`) or invalid JSON is also stored as `rejected`.

The checks catch invented numbers, reversed directions and unsupported labels. They cannot catch a fluent but wrong claim, so the output should be read by a person.

**Staleness.** Each stored answer has `input_hash`, a SHA-256 prefix over the evidence, model and system prompt. The API recomputes the hash and shows the text only if it matches; if holdings, sources, numbers, model or prompt changed, the API reports that regeneration is needed.

**Script behaviour.** Selects (event, country) pairs by `--event`, `--country`, `--all` and `--min-z`; `--dry-run` prints the evidence and makes no API call; answers that are current are skipped unless `--force`. It creates the client with `anthropic.Anthropic()`, which reads `ANTHROPIC_API_KEY` from the environment.

**Audit of hand-written answers (2026-11-29).** Forty drafts (every country at least 3 times its normal swing on the event day, plus Japan for e1) were cut to 27. An answer is kept only if: its label matches the cited titles; at least 4 of the 5 listed contributors moved the same way as the fund and their weighted-average move is at least about 40% of the fund's (otherwise the home-market companies did not move with the ETF, usually a US-hours timing gap, so no country-specific story is supported); company moves are for the same day as the ETF's; and the text claims only what the evidence shows (the contributor list is the top 5 by absolute contribution among holdings with prices, so it says "largest listed drag", never "largest holding"). Dropped: e5 Netherlands, Spain, Italy, India (top contributors rose while the fund fell), Switzerland, France, UK, Indonesia, Sweden, South Africa (companies barely moved or only one outlier did); e1 and e5 Saudi Arabia (no company data); e2 Taiwan (company moves span 2025-04-02 to 04-07 because of a holiday gap). Cases whose companies moved less or much more than the fund say so in the text (e5 Germany and Mexico, e1 Japan).

**Hand-written answers** (`--from-file`, `import_answers`). Reads a JSON list of `{event, country, label, text, cited_sources}`, builds the same evidence for each pair, runs `validate`, and stores the result with model `claude-code-session` (`MANUAL_MODEL`). It makes no API call. Staleness works the same way, because the hash covers that model name. The text is written by Claude Code in a session, so the panel's "written by an AI model" caveat still applies. The deploy workflow runs it against Firestore on every run, before the export, with `data/explanations_claude_code.json`; the step does not stop the deploy if an answer is rejected (it is then simply not shown). Tests: `ImportAnswersTest` in `tests/test_explain.py`.

**Not done.** Refusal fallbacks are not enabled. The real API call is untested; the tests use a fake client.

## 8. API layer

File: `backend/api.py`. Details of each endpoint are in [API.md](API.md); this section covers behaviour.

- **Computation.** `_compute(event_id)` builds, for each country with price data, the reaction (`vol`, `moves`, `z`) and trace, then the event magnitude and world trace. Cached per event for the process lifetime.
- **Series cache.** `_series()` loads all 23 ETF series once.
- **Store.** Reads from SQLite or Firestore per `AFTERSHOCK_DB`. `db.connect` reuses one Firestore client per project (creating one is slow, and `_explanation` connects on every request), so `close()` on a Firestore store does nothing.
- **Holdings cache.** `_holdings_data()` loads every report of every fund and the company price series for any symbol in them, once. `_contributors` returns `status: "ok"` with four per-window lists, or `status: "unavailable"` with a reason.
- **Explanations.** `_explanation` reads SQLite on each request and returns `ok` or `unavailable` with a reason (missing, rejected, or stale).
- **Errors.** Unknown event or country gives HTTP 404 with `{"detail": "..."}`.
- **CORS.** Only `http://localhost:5173`, GET only.
- **Country payload.** `reaction_payload(event_id, code, holdings=True)` builds the country response (raises `LookupError` for an unknown event or country, which the endpoint turns into 404). With `holdings=False` it replaces contributors, and any explanation written from contributor evidence, with a `hidden` state. The static export uses it.
- **Event list extras.** `fell` (countries with a negative event-day move), `countries` (count with a value) and `largest_fall` (the country with the most negative event-day percent move, or null if none fell) are computed in `list_events`.

Consequence of the caches: restart the API after changing prices or holdings. Explanations do not need a restart.

## 9. Scripts

| Script | Purpose | Notes |
| --- | --- | --- |
| `scripts/fetch_history.py` | Download ETF daily history | `--with-holdings` also refreshes the company symbols in each fund's latest holdings report. Default start 2019-01-01 (covers 2020 events plus a volatility lookback). Fetches from five days before the last stored date; `--full` refetches; 0.6s pause between symbols. Safe to re-run. |
| `scripts/check_events.py` | Print the reaction table per event | Used to sanity-check the numbers against what happened. |
| `scripts/import_nport.py` | Load holdings from an SEC N-PORT data set; map symbols; fetch company prices | See section 6. One or more `DATASET` arguments, each a ZIP or an extracted folder; `--etf`, `--top`, `--fetch-prices`, `--dry-run`, `--db`. Reading a data set takes a few minutes. |
| `scripts/import_holdings.py` | Load a fund-provider holdings file (private use only) | See section 6. |
| `scripts/generate_explanations.py` | Generate and cache explanations | See section 7. |
| `scripts/migrate_to_firestore.py` | Copy SQLite into Firestore | `firestore://PROJECT_ID`; `--source`, `--dry-run`. Copies prices (adj_close only), every holdings report of every fund and explanations, not the fetch log. Overwrites cloud documents with the local data. |
| `scripts/fetch_published_data.py` | Download the live site's published JSON (events, event details, country files) | `web/static/data/`; stdlib only, no database or secrets; used by the pull-request workflow |
| `scripts/export_static.py` | Write the API responses as static JSON | `web/static/data/` by default; removes and rewrites only `events.json` and `events/` there. `--no-holdings` hides contributors and the explanations that used them. Reuses `backend/api.py`, so needs fastapi. |
| `web/scripts/build_map.mjs` | Precompute map paths | `npm run map`; see section 10. |

## 10. Front end

Stack: SvelteKit 3, Svelte 5 (runes), TypeScript strict, `adapter-static` with an SPA fallback, `ssr = false`. Config is in `vite.config.ts` (the adapter and the `/api` proxy to port 8000). Source files import from `src/lib` through package.json subpath imports (`"imports": {"#lib/*": "./src/lib/*"}` in `web/package.json`), written with the file extension (`#lib/format.ts`, `#lib/prefs.svelte.ts`) because TypeScript does not guess extensions for subpath imports; `tsconfig.json` sets `allowImportingTsExtensions` for that. This replaced the `$lib` alias, which SvelteKit 3 deprecates. Fonts load from Google Fonts in `app.html`. Analytics: `src/lib/analytics.ts` (saved choice in localStorage key `aftershock.analytics`: `granted` or `denied`; `loadAnalytics` adds the gtag script for `G-TT2HC7KF35` once) and `src/lib/components/ConsentNotice.svelte` (fixed bottom notice with Decline and Accept, shown to everyone with no saved choice, mounted in `+layout.svelte`). Playwright: `playwright.config.ts` starts every test with the choice already `denied` so the notice never covers the page; `e2e/consent.spec.ts` (desktop project) clears that and checks no request to Google before accepting or after declining, and the tag loads after accepting and on a reload. Limitation: no way yet to change the choice after making it (clear site data).

### State and data flow

`routes/+page.svelte` owns all state: `events`, `eventId`, `detail`, `countryDetail`, `win` (0 to 3), `mode` (`z` or `raw`), `view` (`map`, `tiles` or `compare`), `mix` and `useMix` (portfolio lens and whether the compare view uses it), `selected` (default `JP`), `zoomed`. On mount it loads the list, then the first event. An `$effect` fetches the selected country's detail whenever the event or country changes; if that request fails, `countryError` is passed to the panel as `failed` and shown in place of "Loading…". Keys (ignored while typing or with a modifier; arrow keys are left alone so scrolling works): `?` toggles tips, `j`/`k` next/previous event in list order (category filter ignored), `1` to `4` pick the window when it has data. The header Share button uses the system share sheet when there is one, else copies the link and reads "Link copied" for 1.8 seconds. Deep links: `?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw&tab=country`. An `$effect` writes the same parameters back with `replaceState` (inside `untrack`; without it the effect re-runs forever and the page never renders), so the address always reflects the view and a reload or shared link restores it. While loading, a pulsing skeleton of the three panes shows; if loading fails an error with a "Try again" button shows. When an event loads, an unknown `selected` code falls back to the first country, and a window with no data for any country falls back to the event day. The header has a square "?" button (right of the data tag; on screens under 600px the tag and button sit on their own full-width row) that toggles help tips; pressing `?` anywhere outside a text field does the same. The button has its own always-on tip saying what it does and the current state. State is in `lib/prefs.svelte.ts`: default on, except off when the system asks for reduced motion and nothing is saved; a saved choice always wins; remembered in the browser's localStorage under `aftershock.helpTips`, read on mount; storage failures are ignored). When off, `Tip` shows no popover and drops its dotted underline, help cursor and extra tab stop.

### Components (`src/lib/components`)

| Component | Role |
| --- | --- |
| `EventList.svelte` | Search box (matches title, category, date text) above the category chips; "No events match" when empty.  Left pane: category chips, event cards with date, serif title, magnitude badge, mirrored envelope trace, "N of 23 fell · largest fall XX -N.N%". |
| `Tip.svelte` | Respects the header toggle. Hover, keyboard-focus and tap tip (260px popover, fixed position so scrolling panes do not clip it, hides on scroll or Escape). Wraps a label or button; `focusable={false}` when the child is already focusable. |
| `lib/tips.ts` | The tip wording, one entry per label (magnitude, fell, largest fall, normal swing, windows, measure modes, how unusual, reaction over time, why it moved, contributors, ETF, currency). Update it with the formulas in section 4. |
| `EventCenter.svelte` | Centre pane: headline and note, three KPIs, world trace with window markers, window and view and measure controls, map or tiles, legend, method note. "Fell at this point" and "Up after one month" count only countries with a value for that window ("N of M"); with none they show "n/a, not enough trading days yet", and window buttons with no data are disabled. |
| `WorldMap.svelte` | The map (below), with pinch, drag and button zoom. |
| `CompareView.svelte` | The "Compare" view (third button next to World map and Tiles; replaces the map and hides the colour legend): one country, or the portfolio mix ("Your portfolio" in its dropdown), across every event at the chosen window. Summary line ("fell in N of M events, median, average"), then one row per event in list order: date, title, magnitude pill, a diverging bar and the value (x normal swing with the % move beside it, or % move; a mix is always % move). Events with no value at the window (recent ones) show n/a and are left out of the counts, which the summary says. A row opens that event (the view stays; the centre pane does not scroll back up). Loads every event's detail once (`getEventCached`, about 80 KB each, only when the view is first opened) with a retry on failure. Maths in `lib/compare.ts` (`rowFor`, `summarise`). "Fell" always counts the % move. |
| `PortfolioLens.svelte` | "Your portfolio" box under the legend (a `<details>`, open when a mix exists): add countries from a dropdown, give each a weight, see the weighted % move at all four windows and each country's contribution in points at the chosen window. Maths in `lib/portfolio.ts`: weights are normalised over the countries that have a value for the window (a country with no value yet is left out and named in a note), result = sum of share x ETF % move. No rebalancing after the event day, dollar ETF prices, no fees; the box says it is history, not advice. The mix is kept in the address as `pf=JP:40,US:60` (validated against the event's countries); nothing is stored. |
| `TileGrid.svelte` | 14-column tile grid, positions from `layout.ts`. |
| `CountryPanel.svelte` | Right pane: "Jump to country" dropdown (alphabetical, a native select), move, "how unusual" gauge, reaction over time, currency against the dollar (four windows; a labelled note for the US or a country without data), why it moved, contributors (the "pts" figure never wraps) and sources. The last three are native `<details>` sections, collapsed by default (the header of each stays visible, with a chevron; "Why it moved" also shows its label chip); a section the reader opens stays open when another country is picked. |

### Library (`src/lib`)

- `api.ts`: `listEvents`, `getEvent`, `getCountry` (fetch wrappers) and `getEventCached` (each event once, for the compare view). Reads `/api/...` normally; in `--mode static` (`npm run build:public`) reads `/data/...json` instead.
- `types.ts`: TypeScript mirrors of the API shapes, including the `ok`, `unavailable` and `hidden` variants.
- `format.ts`: number formatting, colour scales, envelope and signed-line point builders.
- `layout.ts`: tile positions and the list of small countries.
- `geo.json`: generated map data (about 110 KB).
- `geo.ts`: `projectLatLon`, places a latitude/longitude on the map (not used by the page today; kept for company markers).
- `visible.ts`: `whenMostlyVisible`, calls back once an element is mostly on screen (the self-drawing trace starts from it).
- `compare.ts`: the compare view maths (`rowFor`, `summarise`).
- `portfolio.ts`: the portfolio lens maths (`parseMix`, `mixText`, `evaluate`).

### Map construction and zoom

`web/scripts/build_map.mjs` reads `world-atlas/countries-110m.json`, projects with `geoNaturalEarth1().fitExtent([[2,2],[998,518]], Sphere)` into a 1000x520 space, and writes for each tracked country: `d` (SVG path), `bb` (zoom frame), `cen` (centroid of the largest polygon), `name`. It also writes `proj` (`k`, `tx`, `ty`: the fitted scale and translate) so `web/src/lib/geo.ts` can place any latitude/longitude exactly where d3 would. Antarctica is dropped; the other countries are merged into one `rest` path.

The zoom frame `bb` is the bounds of the polygons at least 30% of the largest polygon's area, so Hokkaido stays in view for Japan while Alaska does not stretch the US frame.

In the browser one SVG holds a `<g>` whose CSS transform is `translate(tx, ty) scale(k)` with an 0.8s transition. For a selected country with frame `[x0, y0, x1, y1]`: `k = max(1.4, min(9, W / (bw x 2.4), H / (bh x 2.4)))`, with `tx, ty` centring the frame. Strokes use `vector-effect: non-scaling-stroke` so outlines keep their width. NL, CH and IL get small click dots in world view. Countries are drawn with the selected one last.

The visitor can also zoom by hand: two-finger pinch, one-finger or mouse drag when zoomed in, Ctrl + wheel (a trackpad pinch sends this), and the + and - buttons. A hand zoom (`pz`, 1x to 12x, clamped so the map always fills the frame) replaces the automatic zoom until another country or event is picked or "World view" is pressed; the CSS transition is off while a finger is down. The map's `touch-action` is `pan-y` at 1x (the page still scrolls vertically; the browser's own pinch is replaced by ours) and `none` once zoomed in. A drag or pinch does not count as a tap on a country. The small-country click dots are hidden while zoomed.

### Colour scales (`format.ts`)

Fell ramp `#3A3D43 > #7F2A33 > #B3303C > #DE3A49 > #F5455A`; rose ramp `#3A3D43 > #24508F > #2A66DB > #2F74F0 > #4C8BFF`. Step thresholds on the absolute value: for "vs normal", under 0.3, 1, 2, 3, above 3; for "% move", under 0.5, 1.5, 3, 5, above 5. A missing value is the land colour.

### Traces

The world envelope is the mean `|z|` mirrored around the centre line, normalised to 4 (so 4x or more fills the height). The country trace is the signed daily `z` as a line, normalised to the larger of 3 and the series' maximum `|z|`, with a dashed line at the event day. Window markers sit at trace offsets 0, 1, 5 and 21, with labels staggered to avoid overlap.

### Empty states

Every missing piece shows a labelled box with the reason from the API: no holdings for that fund, no explanation yet, a rejected or stale explanation, no sources. Nothing is filled with sample text.

## 11. Visual design

From `aftershock-mock.dc.html` and the brief. Flat design on a gray base: page `#1E2024`, panels `#2A2C31`, neutral tile `#3A3D43`, land `#2E3136`; text `#F2F3F5`, muted `#A0A4AD`. Red for fell, blue for rose; no orange. Inter for interface text (800 for the wordmark, names and numbers), JetBrains Mono for labels and numbers, Newsreader serif only for event titles in the list and the big event headline. The motif is the seismograph: trace lines and magnitude badges. The header wordmark reads "Aftershock" (800, uppercase) plus "Earth" in blue (500): on load the seismograph line draws itself and the letters of "Aftershock" tremor in a staggered wave; hovering the brand replays both. Both are off under prefers-reduced-motion. Self-drawing world trace (`EventCenter.svelte`): once the trace is mostly on screen (`whenMostlyVisible` in `web/src/lib/visible.ts`), a blue pen sweeps left to right over 1.4 s, the trace is revealed behind it (`clip-path`), each window mark and label fades in as the pen reaches it, and a dot pulses on the event-day mark; it replays for each event, stays hidden (paused) until then, and is off under reduced motion (the trace is then simply shown). Polish (CSS only, all off under prefers-reduced-motion): buttons and segmented controls ease between states and show a hover border; event cards fade in with a short stagger, lift on hover and carry a blue bar on the left when selected; tiles scale up on hover and fade between colours when the window changes; the search box has a blue focus ring; the how-unusual needle slides; panels and boxes share a 1px `--line` border and 6px radius. Second pass (also CSS only): a faint blue glow at the top of the page; the header has a hairline underneath and a glowing seismograph line; the data tag and magnitude badges are pills; KPI cards lift on hover; map countries brighten on hover and the selected country's dot pulses; the map hover label and the phone bottom bars are translucent with blur; tooltips fade in; the how-unusual gauge track tints blue on the left and red on the right; source cards tint on hover; contributor rows have faint dividers; the country dropdown has the same blue focus ring as search. Third pass: dark native controls (`color-scheme`), blue accent colour for native widgets, smooth scrolling, font smoothing and tabular numbers; selected buttons glow (blue ones) or cast a shadow; balanced and pretty text wrapping on titles and notes; the world trace and gauge needle glow; the loading skeleton shimmers; empty states have a soft fill; links have a longer underline offset that thickens on hover; contributor chips are pills; the active phone tab has a blue tint. Fourth pass: panels have a soft drop shadow; KPI cards have a blue top edge; the event category is a small pill and the event list fades at its top and bottom edges; tiles have 4px corners and an offset selection outline; section headers tint on hover; dotted tip underlines brighten on hover; the map's zoom-out button lifts on hover. Fifth pass, a spacing audit (steps of 4, 8, 12, 16, 20 px): desktop panels pad 20px and space their blocks 16px; in the centre panel the headline sits 12px below the date and magnitude row and the note 12px below the headline, KPI cards have 12px padding and gaps and single-line labels, the world trace has 16px side padding and a header that never wraps mid-label, the controls are two deliberate rows (reaction windows, then view on the left and measure on the right) with an extra 8px of space above them, and the map and legend sit 4px closer to the controls than the other blocks so the related items read as one group; phones keep the tighter 12px spacing. Also: disabled buttons have a dashed border, the help button turns blue when tips are on, Share and help get a blue hover border, the selected tile glows, cards show a blue keyboard focus ring, and the data tag has a blue dot. Sixth pass: selects share one chevron; the search clear button is dimmed; panels do not scroll the page behind them (`overscroll-behavior`); the selected event card's sparkline is stronger and cards press down slightly when clicked; the country header has 4px more room above it; window values in the country panel are 13px; tiles show a blue keyboard focus ring; phone panes fade in when switched; the phone wordmark stays on one line (smaller under 400px) and the reaction-window buttons shrink to 11px under 400px so "Event day" does not wrap. Tokens are CSS variables in `app.css`. Mobile (under 1000px wide): one pane at a time, chosen from a fixed bottom tab bar (Events, Reaction, Country; deep link `?tab=events|country`). Picking an event jumps to Reaction, and swiping left or right moves between the three panes (not when the drag starts on the map or tiles, which scroll sideways, in a search box or dropdown, or is mostly vertical); on Reaction a fixed bar shows the selected country's move and opens Country. Under 700px the Reaction pane puts the window/view/measure controls and the map or tiles right after the headline, with the stats and world trace below; controls become a 4-column and 2-column grid; the map and tile grid scroll sideways (min width 780px and 560px) so small countries stay tappable, and a zoom scrolls the map to the selected country. Touch devices (`pointer: coarse`) get 44px buttons; the viewport uses `viewport-fit=cover` with safe-area padding. The colour legend shows all nine shades (`LEGEND` in `format.ts`) and states the step sizes (`Z_STEPS` 0.3, 1, 2, 3 x; `RAW_STEPS` 0.5, 1.5, 3, 5 %); map countries carry their value in the screen-reader label; the centre pane returns to the top when the event changes. Desktop (1000px and up) is three panes; the pane wrappers use `display: contents` there so each panel scrolls on its own (the `.pane.active` rule must be overridden too, or the centre panel stops scrolling). The map shows the name and value of the country under the pointer or keyboard focus at its bottom-left. `static/favicon.svg` is the tab icon; `manifest.webmanifest`, `icon-192.png`, `icon-512.png` and `apple-touch-icon.png` (a full-bleed version of the same mark, made once from an HTML render) let phones add the site to the home screen as a standalone app; `app.html` carries description and Open Graph tags (no preview image yet).

## 12. Testing

| File | Covers |
| --- | --- |
| `tests/test_backend.py` | `AFTERSHOCK_DB` is the default target for scripts. Window moves (base is the close before the event), unusualness, `sqrt` window scaling, insufficient history giving `None`, magnitude and labels; idempotent upserts; incremental fetch and failure handling with a fake provider; Yahoo parsing (null closes, timezone offset, error payload, currency bars dated by their own day and weekend quotes dropped). `daily_trace` and `world_trace` have no direct unit tests; they are exercised only through the API test. |
| `tests/test_api.py` | Endpoints against a synthetic database: list ordering, event shape, sources present and checked (e12 and e13 must have only unchecked sources until verified; the test lists them in `UNVERIFIED_EVENTS`), every event has an epicentre with a place, valid coordinates and a `checked` flag, contributors `ok` and `unavailable`, currency moves (inverted and direct pairs, US `none`, no history `unavailable`, shared euro), 404s. Static export: files equal the API responses; `--no-holdings` gives `hidden` contributors and hides an explanation written from contributor evidence. |
| `tests/test_firestore_store.py` | The Firestore store against an in-memory fake client: price merge, sort and overwrite, one document per symbol with only two arrays, holdings replace and order, reports kept per date (save, replace one date, latest by default, fund replace), explanation round trip, fetch log, and the migration copying everything. The real Firestore is not exercised by tests. |
| `tests/test_nport.py` | N-PORT reading from a folder and a ZIP (latest report, every report oldest first, amendment wins, equities only, same ISIN added, CUSIP fallback, missing fund), the fund table (every ETF, distinct series, known exchange codes), OpenFIGI symbol rules, listing choice, batching and de-duplication with a fake HTTP function, the Swedish alternative, the import storing only the top N and only symbols that have prices, and importing several data sets (every date kept, later filing wins, one mapping per ISIN, re-import replaces only its own dates). The SEC and OpenFIGI are not called by tests. |
| `tests/test_holdings.py` | iShares CSV and `.xls` parsing, symbol mapping, bad file, contribution ranking, skipping holdings with no prices; holiday gaps (a company closed on the fund's event day has no move, a company trading while the fund is closed uses the fund's dates, week and month windows may use a close up to 5 days earlier, stale base closes are rejected, `window_dates` agrees with `window_moves`). |
| `tests/test_explain.py` | Evidence contents, accepted and rejected answers (invented number, small invented measurement, wrong direction, nearest direction word, number after a month or capitalised word, cause without source, bad index, refusal, cut-off answer, bad JSON), request shape (model, schema, effort, max_tokens), hash changes. |
| `web/e2e/desktop.spec.ts`, `web/e2e/mobile.spec.ts` | Browser tests (Playwright, 35 tests) against the static build: list and map load; centre panel scrolls; URL follows the view and deep links restore it; map zoom and hover label; country dropdown; keys (`j`, `k`, `1` to `4`, `?`) and that typing in search ignores them; disabled windows; search and category filter; legend; scroll reset; share fallback; load error with retry; currency section (skipped while the data in use has no currency field); "pts" stays on one line; the three collapsible sections start closed, open and close on click, and keep their state across countries; map zoom buttons, Ctrl + wheel and World view; the compare view (rows, summary, country switch, row opens an event, portfolio mix, `view` and `cmp` in the address); the portfolio lens (weights, result matches the data, `pf` in the address and after reload, Clear). Phone project (Pixel 5 emulation): one pane at a time, tab bar, event pick jumps to Reaction, country bar, no sideways page scroll, 44px buttons, swipe between panes (real touch events), swipe on the map or a mostly vertical drag does not change pane, two-finger pinch zooms the map. `web/e2e/serve.mjs` is the small static server they use. |

All tests run offline with no API key. Front end: `npm run check` and `npm run build`.

## 13. Limitations by piece

| Piece | Limitation |
| --- | --- |
| Symbols | ETFs trade in US hours; Asian and European reactions can be a day late or early. |
| Provider | Unofficial endpoint; the owner accepted the licensing risk on 2026-11-28. GitHub-hosted runners could fetch it on 2026-11-28; if it starts blocking them, the scheduled fetch fails and nothing deploys. |
| Metrics | `sqrt(k)` scaling assumes independent daily moves; volatility uses a trailing year before the event, so a calm prior year inflates `z`. |
| Events | Thirteen events. e1 to e8 were verified by the owner on 2026-11-28, and e9 to e11 (added 2026-11-29) on 2026-11-29; e12 and e13 (added 2026-11-29) await verification. Event magnitude averages all 23 countries, so single-country shocks (e9 to e11) rate only Minor or Moderate (4.5 to 5.1) even though one country moved 4 to 8 times its normal swing. e7 and e8 are recent, so their later windows have no data yet (the UI shows n/a and disables those window buttons). |
| Sources | All checked by the owner; mostly secondary sources, few primary ones. |
| Cloud store | Firestore keeps only `adj_close`. |
| Currency | Same unofficial Yahoo endpoint. Daily closes are at midnight London time, not at the US close, so the event-day currency move can include a few hours after the fund's close. Euro countries share one line. Pegged currencies (the riyal) show almost no movement by design. Not part of the explanation evidence. |
| Holdings | SEC N-PORT, quarterly: each event uses the fund's latest report before it, so weights are up to about a quarter older than the event (events before the earliest loaded report use the earliest one and say so); top 10 per fund get prices (28% to 74% of the fund; India 8%, Saudi Arabia none); US uses the iShares Core S&P 500 ETF as a stand-in for SPY; local-currency moves. Company prices come from the same unofficial Yahoo endpoint as the ETFs. OpenFIGI's terms do not clearly cover its ticker field (not displayed). |
| Explanations | Not yet generated; titles only (articles not read); the checks cannot catch a plausible wrong claim; no refusal fallback; event day only. |
| API | Single-process caches; CORS fixed to localhost; no auth or rate limiting. |
| Front end | No company markers on the zoomed map; no end-to-end tests; the dev server rendered blank in a headless browser test (the production build worked), so check `npm run dev` in a normal browser. |
