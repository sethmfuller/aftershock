"""SQLite storage for daily prices."""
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


def connect(path=DEFAULT_DB):
    path = Path(path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_prices(conn, symbol, rows):
    """rows: iterable of dicts with keys date, open, high, low, close, adj_close, volume."""
    data = [
        (symbol, r["date"], r.get("open"), r.get("high"), r.get("low"),
         r.get("close"), r.get("adj_close"), r.get("volume"))
        for r in rows
    ]
    conn.executemany(
        """INSERT INTO prices (symbol, date, open, high, low, close, adj_close, volume)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(symbol, date) DO UPDATE SET
             open=excluded.open, high=excluded.high, low=excluded.low,
             close=excluded.close, adj_close=excluded.adj_close, volume=excluded.volume""",
        data,
    )
    conn.commit()
    return len(data)


def last_date(conn, symbol):
    row = conn.execute("SELECT MAX(date) AS d FROM prices WHERE symbol=?", (symbol,)).fetchone()
    return row["d"]


def closes(conn, symbol):
    """Sorted list of (date, adj_close) with missing values dropped."""
    cur = conn.execute(
        "SELECT date, adj_close FROM prices WHERE symbol=? AND adj_close IS NOT NULL ORDER BY date",
        (symbol,),
    )
    return [(r["date"], r["adj_close"]) for r in cur]


def log_fetch(conn, symbol, provider, rows, status, detail=None):
    conn.execute(
        "INSERT INTO fetch_log (symbol, fetched_at, provider, rows, status, detail) "
        "VALUES (?, strftime('%Y-%m-%dT%H:%M:%SZ','now'), ?, ?, ?, ?)",
        (symbol, provider, rows, status, detail),
    )
    conn.commit()


def replace_holdings(conn, etf, rows):
    """Replace all stored holdings for one ETF. rows: dicts with the holdings columns."""
    conn.execute("DELETE FROM holdings WHERE etf=?", (etf,))
    conn.executemany(
        "INSERT OR REPLACE INTO holdings (etf, ticker, name, weight, exchange, yahoo_symbol, as_of, source) "
        "VALUES (?,?,?,?,?,?,?,?)",
        [(etf, r["ticker"], r["name"], r["weight"], r.get("exchange"), r.get("yahoo_symbol"),
          r.get("as_of"), r["source"]) for r in rows],
    )
    conn.commit()
    return len(rows)


def holdings(conn, etf, limit=None):
    q = "SELECT * FROM holdings WHERE etf=? ORDER BY weight DESC"
    if limit:
        q += " LIMIT %d" % int(limit)
    return [dict(r) for r in conn.execute(q, (etf,))]


def save_explanation(conn, event_id, country, r):
    import json as _json
    conn.execute(
        "INSERT OR REPLACE INTO explanations (event_id, country, input_hash, model, status, label, text, "
        "cited_sources, problems, created_at) VALUES (?,?,?,?,?,?,?,?,?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))",
        (event_id, country, r["hash"], r["model"], r["status"], r.get("label"), r.get("text"),
         _json.dumps(r.get("cited_sources") or []), _json.dumps(r.get("problems") or [])))
    conn.commit()


def get_explanation(conn, event_id, country):
    row = conn.execute("SELECT * FROM explanations WHERE event_id=? AND country=?", (event_id, country)).fetchone()
    return dict(row) if row else None
