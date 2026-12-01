# Aftershock Earth backend API

Written for developers calling or changing the HTTP API (the web app is its only client today). For how the server works internally see [DESIGN.md](DESIGN.md) section 8; for the overall system see [ARCHITECTURE.md](ARCHITECTURE.md).

## Overview

| | |
| --- | --- |
| Implementation | FastAPI, `backend/api.py` |
| Run | `.venv/bin/uvicorn backend.api:app --port 8000` (from the project root) |
| Base URL (dev) | `http://localhost:8000`; the web dev server proxies `/api` to it, so the browser uses `/api/...` on port 5173 |
| Format | JSON, UTF-8 |
| Methods | `GET` only. The API is read-only |
| Auth | None |
| CORS | Allows only `http://localhost:5173`, `GET` |
| Generated docs | `/docs` (Swagger UI), `/redoc`, `/openapi.json`. These list the routes but not the response shapes, because the handlers return plain dicts; this document is the reference for shapes |

## Endpoints at a glance

| Method and path | What it does |
| --- | --- |
| `GET /api/events` | List all curated events, newest first, with magnitude, a world trace and summary counts. Powers the left-hand list. |
| `GET /api/events/{event_id}` | Everything for one event: headline fields, linked sources, and all 23 countries' moves, unusualness and daily traces. Powers the centre pane, map and tiles. |
| `GET /api/events/{event_id}/countries/{code}` | One country's reaction to one event, plus company contributors and the cached explanation. Powers the right-hand panel. |

## Conventions

**Event ids** are `e1` to `e8` (see the list endpoint). **Country codes** are the two-letter codes in the table below; the path parameter is case-insensitive (`jp` works).

| Code | Country | Fund | Code | Country | Fund |
| --- | --- | --- | --- | --- | --- |
| US | United States | SPY | IN | India | INDA |
| CA | Canada | EWC | CN | China | FXI |
| MX | Mexico | EWW | KR | South Korea | EWY |
| BR | Brazil | EWZ | JP | Japan | EWJ |
| GB | United Kingdom | EWU | TW | Taiwan | EWT |
| FR | France | EWQ | ID | Indonesia | EIDO |
| ES | Spain | EWP | AU | Australia | EWA |
| NL | Netherlands | EWN | TR | Turkey | TUR |
| DE | Germany | EWG | IL | Israel | EIS |
| CH | Switzerland | EWL | SA | Saudi Arabia | KSA |
| IT | Italy | EWI | ZA | South Africa | EZA |
| SE | Sweden | EWD | | | |

**Windows.** Several fields are arrays of four values, always in this order, matching the `windows` array: index 0 `Event day`, 1 `+1 day`, 2 `+1 week`, 3 `+1 month`. They end 1, 2, 6 and 22 trading days after the last close before the event.

**Units.**

- `moves` are percent changes (`-1.89` means -1.89%) from the last close before the event.
- `z` is unusualness: the move divided by the country's typical daily swing scaled by the square root of the window's days; `-4.1` means "4.1x a normal swing, down".
- `vol` is the country's typical daily swing in percent (standard deviation of daily returns over the year before the event).
- `magnitude` is an earthquake-style score, at most 9.9; `level` is one of `Minor`, `Moderate`, `Strong`, `Major`, `Great`.
- Dates are `YYYY-MM-DD`.

**Null values.** `moves`, `z` and `vol` can be `null` when there is not enough price history (for example an event near the end of the data, or fewer than 60 days of history before it). `magnitude` and `level` are `null` if no country has an event-day value. Clients must handle `null`.

**Honest empty states.** Pieces that are not available are returned as an object with `status: "unavailable"` (or `"hidden"`, see "Static export") and a human-readable `detail`, not as an error and not as placeholder data.

**Errors.** Unknown event or country returns HTTP 404 with `{"detail": "unknown event"}` or `{"detail": "unknown country"}`. There are no other application-level errors. With an empty or missing price database the server does not fail: the list returns events with `magnitude: null`, `countries: 0` and `largest_fall: null`, the event detail has an empty `countries` array, and every country request returns 404 `unknown country`. Check `countries` in the list before assuming data is loaded.

**Caching.** Computed events, price series and holdings are cached in the server process, so restart the API after changing prices or importing holdings. Explanations are read from the database on every request and appear without a restart.

---

## GET /api/events

Lists the curated events, newest first (by `date`).

**Response:** a JSON array. Each item:

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | string | Event id, such as `e1`. |
| `date` | string | First trading day on which markets could react. |
| `title` | string | Event title. |
| `cat` | string | `Markets`, `Policy` or `Shocks`. |
| `magnitude` | number or null | Event magnitude: `min(9.9, 3.6 + 1.5 x mean abs(z on event day))` across countries. |
| `level` | string or null | Label for the magnitude. |
| `world_trace` | array | 41 points `{offset, z}`, from offset -10 to +30 trading days around the event. `z` is the mean of the absolute daily unusualness across countries (always positive). Offset 0 is the event day. |
| `fell` | integer | Number of countries with a negative event-day move. |
| `countries` | integer | Number of countries with an event-day value (usually 23). |
| `largest_fall` | object or null | `{code, move}`: the country with the most negative event-day percent move. `null` if no country fell. |

**Example** (abbreviated; real values vary with the data):

```json
[
  {
    "id": "e2",
    "date": "2025-04-03",
    "title": "US announces sweeping tariffs",
    "cat": "Policy",
    "magnitude": 6.57,
    "level": "Strong",
    "world_trace": [{ "offset": -10, "z": 0.68 }, "... 40 more points"],
    "fell": 20,
    "countries": 23,
    "largest_fall": { "code": "TW", "move": -5.01 }
  },
  "..."
]
```

---

## GET /api/events/{event_id}

Full detail for one event.

**Path parameter:** `event_id`, such as `e1`. Unknown id returns 404.

**Response fields:**

| Field | Type | Meaning |
| --- | --- | --- |
| `id`, `date`, `title`, `cat` | string | As in the list. |
| `note` | string or null | A short factual note from the project (for example the timing caveat for Aug 5 2024). Not generated text. |
| `sources` | array | Linked sources for the event, below. |
| `epicentre` | object or null | Where the event happened, not used by the site today (the map ripple that started from it was removed 2026-12-01): `place` (string), `lat`, `lon` (degrees), `checked` (boolean, `false` until the owner confirms it; all current ones were confirmed on 2026-11-29). Curated in `backend/events.py` (`EPICENTRES`); `null` for an event without one (the ripple then starts from the map's centre). Not shown as text. |
| `magnitude`, `level` | number or null, string or null | As in the list. |
| `windows` | array of 4 strings | Window labels, in the order used by `moves` and `z`. |
| `world_trace` | array | As in the list. |
| `countries` | array | One entry per country that has price data (23 normally), below. |
| `method_note` | string | Caveat: countries are represented by US-listed ETFs, which trade in US hours, so Asian and European reactions can appear a day late or early. |

**`sources[]` items**

| Field | Type | Meaning |
| --- | --- | --- |
| `outlet` | string | Publication or organisation. |
| `title` | string | Headline. Some titles are reconstructed from URLs and need confirming. |
| `url` | string | Link. |
| `date` | string or null | Only set when the URL or search result stated it. |
| `checked` | boolean | `false` until a person has opened the link and confirmed it supports the event. Currently `true` for all (verified by the owner on 2026-11-28). |

Sources are event-level, not specific to a country.

**`countries[]` items**

| Field | Type | Meaning |
| --- | --- | --- |
| `code`, `name`, `etf` | string | Country code, name and the fund used. |
| `vol` | number or null | Typical daily swing, percent. |
| `moves` | array of 4 (number or null) | Percent moves for the four windows. |
| `z` | array of 4 (number or null) | Unusualness for the four windows. |
| `trace` | array | 41 points `{offset, date, z, cum}`: `z` is that day's signed unusualness (daily return divided by `vol`, or null), `cum` is the percent move since the pre-event close (0 before the event). Empty if the event falls outside the data. |

**Example** (abbreviated):

```json
{
  "id": "e1",
  "date": "2024-08-05",
  "title": "Global sell-off as the yen surges",
  "cat": "Markets",
  "note": "Taiwan and Korea show the most unusual moves on the day; Japan's US-listed ETF had already fallen on Jul 31 to Aug 2.",
  "epicentre": {"place": "Tokyo, Japan (yen and Bank of Japan)", "lat": 35.68, "lon": 139.69, "checked": false},
  "sources": [
    {
      "outlet": "The Japan Times",
      "title": "Nikkei plunge",
      "url": "https://www.japantimes.co.jp/business/2024/08/05/markets/nikkei-plunge",
      "date": "2024-08-05",
      "checked": false
    },
    "..."
  ],
  "magnitude": 7.3,
  "level": "Major",
  "windows": ["Event day", "+1 day", "+1 week", "+1 month"],
  "world_trace": ["..."],
  "countries": [
    {
      "code": "JP",
      "name": "Japan",
      "etf": "EWJ",
      "vol": 1.01,
      "moves": [-1.89, -2.37, 1.67, 8.52],
      "z": [-1.87, -1.66, 0.68, 1.80],
      "trace": [{ "offset": 0, "date": "2024-08-05", "z": -1.87, "cum": -1.89 }, "..."]
    },
    "..."
  ],
  "method_note": "Countries are represented by US-listed ETFs, which trade in US hours. Asian and European reactions can appear a day late or early."
}
```

---

## GET /api/events/{event_id}/countries/{code}

One country's reaction to one event, with the pieces that depend on extra data.

**Path parameters:** `event_id` and `code` (case-insensitive). Unknown event or country returns 404.

**Response fields**

| Field | Type | Meaning |
| --- | --- | --- |
| `code`, `name`, `etf`, `vol`, `moves`, `z`, `trace` | | Same as one entry of `countries[]` above. |
| `event` | object | `{id, date, title}` of the event. |
| `contributors` | object | Company contributors, below. |
| `currency` | object | The country's currency against the US dollar, below. |
| `explanation` | object | Cached explanation, below. |
| `method_note` | string | As above. |

### `contributors`

Two possible shapes, distinguished by `status`.

When holdings and company prices exist for the country's fund (all 23 funds have holdings from SEC Form N-PORT; the United States uses the iShares Core S&P 500 ETF; India and Saudi Arabia have few or no priced companies):

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | `"ok"` | |
| `by_window` | array of 4 arrays | For each window (same order as `moves`), up to five companies ranked by absolute contribution. A company's move covers the same dates as the fund's window; a company that did not trade on the last date of the event-day or +1 day window (a local holiday) is left out of it, so a list can be empty. |
| `as_of` | string or null | Report date of the N-PORT filing whose weights were used (YYYY-MM-DD): the fund's latest stored report dated on or before the event, or the earliest stored report if every one is later. |
| `source` | string | Citation, for example "SEC Form N-PORT, iShares MSCI Japan ETF, filed 2026-07-27 (accession 0001004726-26-006437)". |
| `covered_weight` | number | Percent of the fund's weight that has price data (about 8 to 74%, because only the top 10 holdings are priced and some symbols are missing). |
| `detail` | string | Caveat: company moves use home-exchange closes, which can be offset by a day from the US-listed ETF, so contributions may not add up to the ETF's move; a first sentence says which filing the weights come from and how long before (or, if no earlier report is loaded, after) the event it is dated; local-currency moves are not converted to dollars. |

Each company in `by_window[i]`:

| Field | Type | Meaning |
| --- | --- | --- |
| `ticker` | string | Ticker as published by the fund. |
| `name` | string | Company name. |
| `weight` | number | Percent of the fund. |
| `move` | number | The company's percent move over that window, on its home exchange. |
| `contribution` | number | `weight x move / 100`, in percentage points of the fund. |

Otherwise (no holdings loaded, or holdings loaded without company prices):

```json
{ "status": "unavailable", "items": [], "detail": "Holdings are loaded for KSA but company prices are not." }
```

### `currency`

The country's currency against the dollar over the same dates as the fund's four windows (see DESIGN.md section 4). Dollars per unit of local currency, so a rise means the currency strengthened.

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | string | `ok`; `none` (the US: the dollar is the base); or `unavailable` (no history loaded for the pair). |
| `code`, `symbol` | string | ISO currency code (EUR for the five euro countries) and the Yahoo pair. `symbol` appears only when `status` is `ok`; `unavailable` carries `code` alone. |
| `vol` | number or null | The pair's normal daily swing in percent (trailing year before the event). |
| `moves`, `z` | array of 4 numbers or null | Percent move and unusualness for each window, same order and meaning as the country's `moves` and `z`. |
| `detail` | string | Explanation and the daily-close timing caveat, or the reason for `none` or `unavailable`. |

In the static export the field is present in every country file.

### `explanation`

When a generated explanation exists, passed its checks, and was written from the current evidence:

| Field | Type | Meaning |
| --- | --- | --- |
| `status` | `"ok"` | |
| `label` | string | `likely cause`, `possible cause` or `no clear cause`. |
| `text` | string | Two to three sentences, restricted to the evidence. |
| `model` | string | Model that wrote it. |
| `generated_at` | string | UTC timestamp. |
| `cited_sources` | array of integers | Indices into the event's `sources` array. |
| `detail` | string | Notice that an AI model wrote it from the evidence shown and that it can still be wrong. |

Otherwise `{"status": "unavailable", "detail": "..."}`, where `detail` says why:

- no explanation has been generated for this country yet;
- the generated text failed its evidence checks, so it is not shown;
- the evidence changed since it was written, so it needs regenerating.

Explanations describe the **event-day** move only, whichever window the client has selected.

**Example** (abbreviated; no explanation generated yet):

```json
{
  "code": "JP",
  "name": "Japan",
  "etf": "EWJ",
  "vol": 1.01,
  "moves": [-1.89, -2.37, 1.67, 8.52],
  "z": [-1.87, -1.66, 0.68, 1.80],
  "trace": ["..."],
  "event": { "id": "e1", "date": "2024-08-05", "title": "Global sell-off as the yen surges" },
  "contributors": {
    "status": "ok",
    "by_window": [
      [
        { "ticker": "JP3633400001", "name": "Toyota Motor Corp", "weight": 5.95, "move": -13.66, "contribution": -0.81 },
        "... 4 more"
      ],
      "... 3 more windows"
    ],
    "as_of": "2024-05-31",
    "source": "SEC Form N-PORT, iShares MSCI Japan ETF, filed 2024-07-26 (accession 0001752724-24-165578)",
    "covered_weight": 26.6,
    "detail": "Weights are from the fund's SEC filing for 2024-05-31, 2 months before the event, not as of the event date. Company moves use each company's home-exchange closes, ..."
  },
  "explanation": { "status": "unavailable", "detail": "No explanation has been generated for this country yet." },
  "method_note": "Countries are represented by US-listed ETFs, which trade in US hours. Asian and European reactions can appear a day late or early."
}
```

---

## Static export

`scripts/export_static.py` writes these same responses as files, so the public site needs no server (see [RUNNING.md](RUNNING.md)). The shapes are identical; the paths differ:

| API | File under `web/static/data/` |
| --- | --- |
| `GET /api/events` | `events.json` |
| `GET /api/events/{id}` | `events/{id}.json` |
| `GET /api/events/{id}/countries/{code}` | `events/{id}/{CODE}.json` (code upper case) |

The public site is exported with contributors (all from SEC Form N-PORT). With `--no-holdings`, `contributors` is `{"status": "hidden", "items": [], "detail": "Company contributions are not shown in this release."}` for every country that has holdings loaded. An explanation that was written from contributor evidence (its text may name companies) becomes `{"status": "hidden", "detail": "..."}` too. Countries without holdings, and explanations written without contributors, are unchanged. `hidden` is only produced by the export, never by the live API.

---

## Not in the API

- No endpoints for prices, holdings or explanations themselves; they are inputs written by the scripts in `scripts/`.
- No write endpoints, authentication or rate limiting.
- No WebSocket or live data (v2).
- No country-level headlines; sources are event-level.
