"""Firestore storage (the cloud copy of the data). Same methods as db.SqliteStore.

Layout (all collections are private; firestore.rules denies every client, and only code with a
service account or application-default credentials can read or write):

    prices/{symbol}                  {dates: [YYYY-MM-DD ...], adj_close: [float ...]}  one document per symbol
    holdings/{etf}                   {rows: [{etf, ticker, name, weight, exchange, yahoo_symbol, as_of, source}]}
    explanations/{event}_{country}   the columns of the SQLite explanations table
    fetch_log/{timestamp}_{symbol}   one document per fetch attempt

Prices are one document per symbol, not one per day: about 122,000 daily rows would exceed the
free read quota (50,000 a day) every time the site is exported. A symbol's arrays are about 40 KB
against Firestore's 1 MiB document limit, which is enough for decades of daily data.
Only adj_close is kept; open, high, low, close and volume are not used anywhere in the app.
"""
import json


class FirestoreStore:
    def __init__(self, project=None, client=None):
        if client is None:
            from google.cloud import firestore  # imported here so SQLite-only use needs no package
            client = firestore.Client(project=project)
        self.client = client

    def close(self):
        """No-op: db.connect shares one client per project, so callers closing it would break the next caller."""

    def _ref(self, collection, doc_id):
        return self.client.collection(collection).document(doc_id)

    def _get(self, collection, doc_id):
        snap = self._ref(collection, doc_id).get()
        return snap.to_dict() if snap.exists else None

    # prices
    def upsert_prices(self, symbol, rows):
        rows = list(rows)
        if not rows:
            return 0
        data = self._get("prices", symbol) or {}
        by_date = dict(zip(data.get("dates", []), data.get("adj_close", [])))
        for r in rows:
            if r.get("adj_close") is not None:
                by_date[r["date"]] = r["adj_close"]
        dates = sorted(by_date)
        self._ref("prices", symbol).set({"dates": dates, "adj_close": [by_date[d] for d in dates]})
        return len(rows)

    def last_date(self, symbol):
        data = self._get("prices", symbol)
        return data["dates"][-1] if data and data.get("dates") else None

    def closes(self, symbol):
        data = self._get("prices", symbol)
        return list(zip(data["dates"], data["adj_close"])) if data else []

    def symbols(self):
        return sorted(d.id for d in self.client.collection("prices").stream())

    def log_fetch(self, symbol, provider, rows, status, detail=None):
        from .db import now_utc
        ts = now_utc()
        self._ref("fetch_log", "%s_%s" % (ts, symbol)).set(
            {"symbol": symbol, "fetched_at": ts, "provider": provider, "rows": rows, "status": status, "detail": detail})

    # holdings
    def replace_holdings(self, etf, rows):
        keep = ("ticker", "name", "weight", "exchange", "yahoo_symbol", "as_of", "source")
        out = [{"etf": etf, **{k: r.get(k) for k in keep}} for r in rows]
        self._ref("holdings", etf).set({"rows": out})
        return len(out)

    def holdings(self, etf, limit=None):
        data = self._get("holdings", etf)
        rows = sorted(data["rows"], key=lambda r: -r["weight"]) if data else []
        return rows[: int(limit)] if limit else rows

    def holdings_etfs(self):
        return sorted(d.id for d in self.client.collection("holdings").stream())

    # explanations
    def save_explanation(self, event_id, country, r):
        from .db import now_utc
        self._ref("explanations", "%s_%s" % (event_id, country)).set({
            "event_id": event_id, "country": country, "input_hash": r["hash"], "model": r["model"],
            "status": r["status"], "label": r.get("label"), "text": r.get("text"),
            "cited_sources": json.dumps(r.get("cited_sources") or []),
            "problems": json.dumps(r.get("problems") or []),
            "created_at": r.get("created_at") or now_utc()})

    def get_explanation(self, event_id, country):
        return self._get("explanations", "%s_%s" % (event_id, country))

    def all_explanations(self):
        return [d.to_dict() for d in self.client.collection("explanations").stream()]
