"""Storage for prices, holdings, explanations and the fetch log.

Two stores with the same methods: SQLite (a local file; tests and offline work) and Firestore
(`firestore://PROJECT_ID`; see backend/firestore_store.py). `connect(target)` picks one, and the module
functions below delegate to it so callers do not care which.
"""
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "aftershock.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS prices (
    symbol    TEXT NOT NULL,
    date      TEXT NOT NULL,          -- YYYY-MM-DD, exchange-local trading day
    open      REAL,
    high      REAL,
    low       REAL,
    close     REAL,
    adj_close REAL,                   -- split/dividend adjusted; use this for returns
    volume    INTEGER,
    PRIMARY KEY (symbol, date)
);
CREATE TABLE IF NOT EXISTS holdings (
    etf           TEXT NOT NULL,
    ticker        TEXT NOT NULL,      -- as published by the fund
    name          TEXT NOT NULL,
    weight        REAL NOT NULL,      -- percent of the fund
    exchange      TEXT,
    yahoo_symbol  TEXT,               -- symbol used to fetch the company's own prices
    as_of         TEXT,               -- date the weights were published, if known
    source        TEXT NOT NULL,      -- where the file came from
    PRIMARY KEY (etf, ticker)
);
CREATE TABLE IF NOT EXISTS explanations (
    event_id      TEXT NOT NULL,
    country       TEXT NOT NULL,
    input_hash    TEXT NOT NULL,      -- hash of the evidence, model and prompt; a change makes it stale
    model         TEXT NOT NULL,
    status        TEXT NOT NULL,      -- ok | rejected
    label         TEXT,
    text          TEXT,
    cited_sources TEXT,               -- JSON list of source indices
    problems      TEXT,               -- JSON list; why a rejected answer failed its checks
    created_at    TEXT NOT NULL,
    PRIMARY KEY (event_id, country)
);
CREATE TABLE IF NOT EXISTS fetch_log (
    symbol     TEXT NOT NULL,
    fetched_at TEXT NOT NULL,         -- UTC ISO timestamp
    provider   TEXT NOT NULL,
    rows       INTEGER NOT NULL,
    status     TEXT NOT NULL,         -- ok | error
    detail     TEXT
);
"""



FIRESTORE_PREFIX = "firestore://"
_firestore_stores = {}


def now_utc():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_target():
    """Where scripts and the API read and write unless told otherwise: the AFTERSHOCK_DB environment
    variable (a SQLite path or firestore://PROJECT_ID) or the local file."""
    import os
    return os.environ.get("AFTERSHOCK_DB") or str(DEFAULT_DB)


def connect(target=DEFAULT_DB):
    """A SQLite file path (or ":memory:"), or "firestore://PROJECT_ID" for the cloud database."""
    if str(target).startswith(FIRESTORE_PREFIX):
        # One shared client per project: creating a client is slow, and the API connects per request.
        project = str(target)[len(FIRESTORE_PREFIX):] or None
        if project not in _firestore_stores:
            from .firestore_store import FirestoreStore
            _firestore_stores[project] = FirestoreStore(project=project)
        return _firestore_stores[project]
    return SqliteStore(target)


class SqliteStore:
    def __init__(self, path=DEFAULT_DB):
        path = Path(path)
        if str(path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    def upsert_prices(self, symbol, rows):
        data = [
            (symbol, r["date"], r.get("open"), r.get("high"), r.get("low"),
             r.get("close"), r.get("adj_close"), r.get("volume"))
            for r in rows
        ]
        self.conn.executemany(
            """INSERT INTO prices (symbol, date, open, high, low, close, adj_close, volume)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(symbol, date) DO UPDATE SET
                 open=excluded.open, high=excluded.high, low=excluded.low,
                 close=excluded.close, adj_close=excluded.adj_close, volume=excluded.volume""",
            data,
        )
        self.conn.commit()
        return len(data)

    def last_date(self, symbol):
        row = self.conn.execute("SELECT MAX(date) AS d FROM prices WHERE symbol=?", (symbol,)).fetchone()
        return row["d"]

    def closes(self, symbol):
        cur = self.conn.execute(
            "SELECT date, adj_close FROM prices WHERE symbol=? AND adj_close IS NOT NULL ORDER BY date",
            (symbol,),
        )
        return [(r["date"], r["adj_close"]) for r in cur]

    def symbols(self):
        return [r["symbol"] for r in self.conn.execute("SELECT DISTINCT symbol FROM prices ORDER BY symbol")]

    def log_fetch(self, symbol, provider, rows, status, detail=None):
        self.conn.execute(
            "INSERT INTO fetch_log (symbol, fetched_at, provider, rows, status, detail) VALUES (?,?,?,?,?,?)",
            (symbol, now_utc(), provider, rows, status, detail),
        )
        self.conn.commit()

    def replace_holdings(self, etf, rows):
        self.conn.execute("DELETE FROM holdings WHERE etf=?", (etf,))
        self.conn.executemany(
            "INSERT OR REPLACE INTO holdings (etf, ticker, name, weight, exchange, yahoo_symbol, as_of, source) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(etf, r["ticker"], r["name"], r["weight"], r.get("exchange"), r.get("yahoo_symbol"),
              r.get("as_of"), r["source"]) for r in rows],
        )
        self.conn.commit()
        return len(rows)

    def holdings(self, etf, limit=None):
        q = "SELECT * FROM holdings WHERE etf=? ORDER BY weight DESC"
        if limit:
            q += " LIMIT %d" % int(limit)
        return [dict(r) for r in self.conn.execute(q, (etf,))]

    def holdings_etfs(self):
        return [r["etf"] for r in self.conn.execute("SELECT DISTINCT etf FROM holdings ORDER BY etf")]

    def save_explanation(self, event_id, country, r):
        import json as _json
        self.conn.execute(
            "INSERT OR REPLACE INTO explanations (event_id, country, input_hash, model, status, label, text, "
            "cited_sources, problems, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (event_id, country, r["hash"], r["model"], r["status"], r.get("label"), r.get("text"),
             _json.dumps(r.get("cited_sources") or []), _json.dumps(r.get("problems") or []),
             r.get("created_at") or now_utc()))
        self.conn.commit()

    def get_explanation(self, event_id, country):
        row = self.conn.execute("SELECT * FROM explanations WHERE event_id=? AND country=?", (event_id, country)).fetchone()
        return dict(row) if row else None

    def all_explanations(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM explanations")]


def upsert_prices(conn, symbol, rows):
    """rows: iterable of dicts with keys date, open, high, low, close, adj_close, volume.
    The Firestore store keeps only date and adj_close (the only price the app reads)."""
    return conn.upsert_prices(symbol, rows)


def last_date(conn, symbol):
    return conn.last_date(symbol)


def closes(conn, symbol):
    """Sorted list of (date, adj_close) with missing values dropped."""
    return conn.closes(symbol)


def log_fetch(conn, symbol, provider, rows, status, detail=None):
    conn.log_fetch(symbol, provider, rows, status, detail)


def replace_holdings(conn, etf, rows):
    """Replace all stored holdings for one ETF. rows: dicts with the holdings columns."""
    return conn.replace_holdings(etf, rows)


def holdings(conn, etf, limit=None):
    return conn.holdings(etf, limit)


def save_explanation(conn, event_id, country, r):
    conn.save_explanation(event_id, country, r)


def get_explanation(conn, event_id, country):
    return conn.get_explanation(event_id, country)
