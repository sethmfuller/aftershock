"""FastAPI server: events, per-country reactions, traces. Run from the project root:

    .venv/bin/uvicorn backend.api:app --port 8000
"""
import json
import os
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import db, explain, holdings as holdings_mod, metrics
from .events import EPICENTRES, EVENTS, SOURCES
from .symbols import COUNTRIES, CURRENCIES

METHOD_NOTE = (
    "Countries are represented by US-listed ETFs, which trade in US hours. "
    "Asian and European reactions can appear a day late or early."
)

app = FastAPI(title="Aftershock Earth API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["GET"])


def _db_path():
    return db.default_target()


@lru_cache(maxsize=1)
def _series():
    conn = db.connect(_db_path())
    try:
        return {code: db.closes(conn, etf) for code, _, etf in COUNTRIES}
    finally:
        conn.close()


CURRENCY_NOTE = (
    "Dollars per unit of the local currency, so a rise means the currency strengthened. Measured over the same "
    "dates as the fund's windows; currencies trade around the clock, so these are daily closes at midnight London time."
)
FX_END_SLACK_DAYS = 3  # a missing daily bar is replaced by the last earlier close, up to this many days back


@lru_cache(maxsize=1)
def _fx_series():
    """{Yahoo symbol: [(date, dollars per unit)]} for every currency pair that has prices."""
    conn = db.connect(_db_path())
    try:
        out = {}
        for _, sym, inverted in CURRENCIES.values():
            if sym in out:
                continue
            pts = db.closes(conn, sym)
            if inverted:
                pts = [(d, 1.0 / p) for d, p in pts if p]
            if pts:
                out[sym] = pts
        return out
    finally:
        conn.close()


def _currency(code, etf_series, event_date):
    """The country's currency against the dollar over the fund's four windows (see CURRENCY_NOTE)."""
    if code not in CURRENCIES:
        return {"status": "none", "detail": "The US dollar is the base currency, so there is no exchange rate to show."}
    ccy, sym, _ = CURRENCIES[code]
    fx = _fx_series().get(sym)
    if not fx:
        return {"status": "unavailable", "code": ccy, "detail": "No %s exchange-rate history is loaded." % ccy}
    base, ends = metrics.window_dates(etf_series, event_date)
    moves = [metrics.move_between(fx, base, end, FX_END_SLACK_DAYS) for end in ends]
    vol = metrics.typical_daily_vol(fx, event_date)
    zs = [metrics.unusualness(m, vol, k) for m, k in zip(moves, metrics.WINDOW_OFFSETS)]
    return {"status": "ok", "code": ccy, "symbol": sym, "vol": vol, "moves": moves, "z": zs, "detail": CURRENCY_NOTE}


HOLDINGS_CAVEAT = (
    "Company moves use each company's home-exchange closes, which can be offset by a day from the "
    "US-listed ETF, so contributions may not add up to the ETF's move. "
    "Local-currency moves are not converted to US dollars."
)


def _weights_note(as_of, gap_days):
    """One sentence on how far the weights are from the event date; funds report holdings quarterly."""
    if gap_days is None:
        return "The date of these weights is unknown."
    if gap_days >= 0:
        return ("Weights are from the fund's SEC filing for %s, %s before the event, not as of the event date." %
                (as_of, holdings_mod.gap_text(gap_days)))
    return ("No SEC filing from before this event is loaded, so these weights are from %s, %s after the event; "
            "the fund's holdings may have been quite different at the time." % (as_of, holdings_mod.gap_text(gap_days)))


HOLDINGS_HIDDEN = "Company contributions are not shown in this release."


@lru_cache(maxsize=1)
def _holdings_data():
    """({etf: {report date: [holdings]}}, {yahoo_symbol: series}) for ETFs that have holdings loaded."""
    conn = db.connect(_db_path())
    try:
        by_etf, series = {}, {}
        for _, _, etf in COUNTRIES:
            reports = conn.holdings_reports(etf)
            if reports:
                by_etf[etf] = reports
                for rows in reports.values():
                    for h in rows:
                        sym = h["yahoo_symbol"]
                        if sym and sym not in series:
                            pts = db.closes(conn, sym)
                            if pts:  # a symbol with no prices must not count as covered
                                series[sym] = pts
        return by_etf, series
    finally:
        conn.close()


def _contributors(etf, event_date):
    """Contributors using the fund's latest stored report dated on or before the event."""
    by_etf, series = _holdings_data()
    reports = by_etf.get(etf)
    if not reports:
        return {"status": "unavailable", "items": [], "detail": "No holdings file loaded for %s." % etf}
    as_of, gap = holdings_mod.pick_report(list(reports), event_date)
    rows = reports[as_of]
    etf_series = next(s for code, _, e in COUNTRIES if e == etf for s in [_series()[code]])
    per_window = [holdings_mod.contributors(rows, series, etf_series, event_date, w)
                  for w in range(len(metrics.WINDOW_OFFSETS))]
    if not any(per_window):
        return {"status": "unavailable", "items": [], "detail": "Holdings are loaded for %s but company prices are not." % etf}
    return {
        "status": "ok", "by_window": per_window, "as_of": as_of or None, "source": rows[0]["source"],
        "covered_weight": sum(h["weight"] for h in rows if h["yahoo_symbol"] in series),
        "detail": _weights_note(as_of, gap) + " " + HOLDINGS_CAVEAT,
    }


def _explanation(event_id, country, evidence):
    """Cached model answer for this event and country, only if it was made from the same evidence."""
    conn = db.connect(_db_path())
    try:
        row = db.get_explanation(conn, event_id, country["code"])
    finally:
        conn.close()
    if not row:
        return {"status": "unavailable", "detail": "No explanation has been generated for this country yet."}
    if row["status"] != "ok":
        return {"status": "unavailable", "detail": "The generated text failed its evidence checks, so it is not shown."}
    if row["input_hash"] != explain.evidence_hash(evidence, row["model"]):
        return {"status": "unavailable", "detail": "The evidence changed since this was written; it needs regenerating."}
    cited = json.loads(row["cited_sources"] or "[]")
    return {"status": "ok", "label": row["label"], "text": row["text"], "model": row["model"],
            "generated_at": row["created_at"], "cited_sources": cited,
            "detail": "Written by an AI model from the evidence shown in this panel and checked in code; it can still be wrong."}


@lru_cache(maxsize=None)
def _compute(event_id):
    ev = next((e for e in EVENTS if e["id"] == event_id), None)
    if ev is None:
        return None
    series = _series()
    countries, traces = [], []
    for code, name, etf in COUNTRIES:
        s = series.get(code) or []
        if not s:
            continue
        r = metrics.country_reaction(s, ev["date"])
        trace = metrics.daily_trace(s, ev["date"], r["vol"])
        traces.append(trace)
        countries.append({
            "code": code, "name": name, "etf": etf, "vol": r["vol"],
            "moves": r["moves"], "z": r["z"], "trace": trace,
        })
    mag = metrics.event_magnitude([c["z"][0] for c in countries])
    return {
        "id": ev["id"], "date": ev["date"], "title": ev["title"], "cat": ev["cat"],
        "note": ev.get("note"),
        "sources": SOURCES.get(ev["id"], []),
        "epicentre": EPICENTRES.get(ev["id"]),
        "magnitude": mag, "level": metrics.magnitude_label(mag),
        "windows": list(metrics.WINDOW_LABELS),
        "world_trace": metrics.world_trace(traces),
        "countries": countries,
        "method_note": METHOD_NOTE,
    }


@app.get("/api/events")
def list_events():
    """Events with magnitude and world trace, newest first."""
    out = []
    for ev in sorted(EVENTS, key=lambda e: e["date"], reverse=True):
        full = _compute(ev["id"])
        item = {k: full[k] for k in ("id", "date", "title", "cat", "magnitude", "level", "world_trace")}
        day0 = [(c["code"], c["moves"][0]) for c in full["countries"] if c["z"][0] is not None]
        falls = [t for t in day0 if t[1] is not None and t[1] < 0]
        item["fell"] = len(falls)
        item["countries"] = len(day0)
        largest = min(falls, key=lambda t: t[1]) if falls else None
        item["largest_fall"] = {"code": largest[0], "move": largest[1]} if largest else None
        out.append(item)
    return out


@app.get("/api/events/{event_id}")
def get_event(event_id: str):
    full = _compute(event_id)
    if full is None:
        raise HTTPException(404, "unknown event")
    return full


def reaction_payload(event_id, code, holdings=True):
    """One country's reaction to one event, as served by the country endpoint.

    Raises LookupError("unknown event") or LookupError("unknown country"). With holdings=False
    (the public static export) company contributors are replaced by a "hidden" state, and so
    is any explanation that was written from contributor evidence, since its text may name companies.
    """
    full = _compute(event_id)
    if full is None:
        raise LookupError("unknown event")
    country = next((c for c in full["countries"] if c["code"] == code.upper()), None)
    if country is None:
        raise LookupError("unknown country")
    contrib = _contributors(country["etf"], full["date"])
    explanation = _explanation(event_id, country, explain.build_evidence(full, country, contrib))
    if not holdings and contrib["status"] == "ok":
        contrib = {"status": "hidden", "items": [], "detail": HOLDINGS_HIDDEN}
        if explanation["status"] == "ok":
            explanation = {"status": "hidden", "detail": HOLDINGS_HIDDEN}
    return {
        **country,
        "event": {k: full[k] for k in ("id", "date", "title")},
        "contributors": contrib,
        "currency": _currency(country["code"], _series()[country["code"]], full["date"]),
        "explanation": explanation,
        "method_note": METHOD_NOTE,
    }


@app.get("/api/events/{event_id}/countries/{code}")
def get_reaction(event_id: str, code: str):
    try:
        return reaction_payload(event_id, code)
    except LookupError as e:
        raise HTTPException(404, str(e))
