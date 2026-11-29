import math
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db, metrics  # noqa: E402
from backend.providers import YahooChartProvider  # noqa: E402
from scripts import fetch_history  # noqa: E402


def make_series(n=400, start=date(2023, 1, 2), drift=0.0003, shock_day=None, shock=-0.05):
    """Weekday-only synthetic closes with small deterministic wiggle and one optional shock."""
    out, price, d, i = [], 100.0, start, 0
    while len(out) < n:
        if d.weekday() < 5:
            r = drift + 0.004 * math.sin(i * 1.7)
            if shock_day and d.isoformat() == shock_day:
                r = shock
            price *= 1 + r
            out.append((d.isoformat(), price))
            i += 1
        d += timedelta(days=1)
    return out


class FakeProvider:
    name = "fake"

    def __init__(self, fail=()):
        self.fail = set(fail)
        self.calls = []

    def fetch_daily(self, symbol, start, end):
        self.calls.append((symbol, start, end))
        if symbol in self.fail:
            from backend.providers import ProviderError
            raise ProviderError("boom")
        rows = []
        for d, p in make_series():
            if start.isoformat() <= d <= end.isoformat():
                rows.append({"date": d, "open": p, "high": p, "low": p, "close": p, "adj_close": p, "volume": 1})
        return rows


class MetricsTests(unittest.TestCase):
    def test_window_moves_use_close_before_event(self):
        s = make_series(shock_day="2024-02-06", shock=-0.05)
        moves = metrics.window_moves(s, "2024-02-06")
        self.assertAlmostEqual(moves[0], -5.0, places=6)  # event day = the shock exactly
        self.assertEqual(len(moves), 4)

    def test_unusualness_large_for_shock_small_for_noise(self):
        s = make_series(shock_day="2024-02-06", shock=-0.05)
        r = metrics.country_reaction(s, "2024-02-06")
        self.assertLess(r["z"][0], -5)  # normal swing is about 0.3%, so a 5% drop is huge
        calm = metrics.country_reaction(s, "2023-12-04")
        self.assertLess(abs(calm["z"][0]), 3)

    def test_window_scaling_is_sqrt_of_days(self):
        z = metrics.unusualness(4.0, 1.0, 4)
        self.assertAlmostEqual(z, 2.0)

    def test_not_enough_history_gives_none(self):
        s = make_series(n=30)
        self.assertIsNone(metrics.typical_daily_vol(s, "2099-01-01"))

    def test_magnitude_and_labels(self):
        self.assertAlmostEqual(metrics.event_magnitude([2.0, -2.0]), 6.6)
        self.assertEqual(metrics.magnitude_label(6.6), "Strong")
        self.assertEqual(metrics.magnitude_label(9.9), "Great")
        self.assertEqual(metrics.magnitude_label(4.9), "Minor")
        self.assertIsNone(metrics.event_magnitude([None]))
        self.assertEqual(metrics.event_magnitude([100.0]), 9.9)


class DbAndFetchTests(unittest.TestCase):
    def test_upsert_is_idempotent(self):
        conn = db.connect(":memory:")
        rows = [{"date": "2024-01-02", "close": 1.0, "adj_close": 1.0}]
        db.upsert_prices(conn, "X", rows)
        rows[0]["adj_close"] = 2.0
        db.upsert_prices(conn, "X", rows)
        self.assertEqual(db.closes(conn, "X"), [("2024-01-02", 2.0)])

    def test_fetch_incremental_and_failures(self):
        conn_path = ":memory:"
        # Use a real temp file so state persists across the two runs.
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.db")
            prov = FakeProvider(fail={"BAD"})
            logs = []
            fails = fetch_history.run(["GOOD", "BAD"], date(2023, 1, 1), date(2024, 6, 1), path, prov, pause=0, out=logs.append)
            self.assertEqual(fails, ["BAD"])
            conn = db.connect(path)
            n1 = len(db.closes(conn, "GOOD"))
            self.assertGreater(n1, 300)
            # second run only asks for a short overlap window, not the whole range
            prov2 = FakeProvider()
            fetch_history.run(["GOOD"], date(2023, 1, 1), date(2024, 6, 1), path, prov2, pause=0, out=logs.append)
            self.assertGreater(prov2.calls[0][1], date(2024, 4, 1))
            self.assertEqual(len(db.closes(conn, "GOOD")), n1)


class HoldingsReportTests(unittest.TestCase):
    base = {"name": "n", "source": "s"}

    def test_reports_kept_per_date_and_latest_is_default(self):
        conn = db.connect(":memory:")
        db.save_holdings(conn, "EWJ", "2024-05-31", [{"ticker": "A", "weight": 1.0, **self.base}])
        db.save_holdings(conn, "EWJ", "2025-05-31", [{"ticker": "B", "weight": 2.0, **self.base}, {"ticker": "C", "weight": 3.0, **self.base}])
        db.save_holdings(conn, "EWJ", "2024-05-31", [{"ticker": "A2", "weight": 1.5, **self.base}])
        db.save_holdings(conn, "EWY", "2024-05-31", [{"ticker": "Z", "weight": 9.0, **self.base}])
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["2024-05-31", "2025-05-31"])
        self.assertEqual([h["ticker"] for h in db.holdings(conn, "EWJ")], ["C", "B"])
        self.assertEqual([h["ticker"] for h in db.holdings(conn, "EWJ", as_of="2024-05-31")], ["A2"])
        self.assertEqual(db.holdings(conn, "EWJ", as_of="2020-01-01"), [])
        self.assertEqual(db.holdings(conn, "NONE"), [])
        self.assertEqual({d: len(r) for d, r in conn.holdings_reports("EWJ").items()}, {"2024-05-31": 1, "2025-05-31": 2})
        self.assertEqual(conn.holdings_etfs(), ["EWJ", "EWY"])
        db.replace_holdings(conn, "EWJ", [{"ticker": "N", "weight": 1.0, "as_of": "2026-01-31", **self.base}])
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["2026-01-31"])
        self.assertEqual(db.holdings_dates(conn, "EWY"), ["2024-05-31"])

    def test_unknown_report_date_is_stored_and_returned_as_none(self):
        conn = db.connect(":memory:")
        db.replace_holdings(conn, "EWJ", [{"ticker": "A", "weight": 1.0, **self.base}])
        self.assertIsNone(db.holdings(conn, "EWJ")[0]["as_of"])

    def test_old_database_with_one_report_per_fund_is_upgraded_in_place(self):
        import os
        import sqlite3
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        raw = sqlite3.connect(path)
        raw.execute("CREATE TABLE holdings (etf TEXT NOT NULL, ticker TEXT NOT NULL, name TEXT NOT NULL, weight REAL NOT NULL, "
                    "exchange TEXT, yahoo_symbol TEXT, as_of TEXT, source TEXT NOT NULL, PRIMARY KEY (etf, ticker))")
        raw.execute("INSERT INTO holdings VALUES ('EWJ','A','Toyota',5.0,NULL,'7203.T','2026-07-31','SEC')")
        raw.execute("INSERT INTO holdings VALUES ('EWJ','B','Sony',3.0,NULL,NULL,NULL,'SEC')")
        raw.commit()
        raw.close()
        conn = db.connect(path)
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["", "2026-07-31"])
        self.assertEqual(db.holdings(conn, "EWJ")[0]["yahoo_symbol"], "7203.T")
        db.save_holdings(conn, "EWJ", "2025-07-31", [{"ticker": "A", "weight": 4.0, **self.base}])  # new key works
        self.assertEqual(len(db.holdings_dates(conn, "EWJ")), 3)
        conn.close()
        db.connect(path).close()  # a second open is a no-op


class YahooParseTests(unittest.TestCase):
    def test_parse_skips_null_closes_and_applies_offset(self):
        payload = {"chart": {"result": [{
            "meta": {"gmtoffset": -18000},
            "timestamp": [1704205800, 1704292200, 1704378600],  # 14:30 UTC on Jan 2, 3, 4 2024
            "indicators": {
                "quote": [{"open": [1, 2, None], "high": [1, 2, None], "low": [1, 2, None],
                           "close": [1.5, 2.5, None], "volume": [10, 20, None]}],
                "adjclose": [{"adjclose": [1.4, 2.4, None]}],
            }}], "error": None}}
        rows = YahooChartProvider.parse(payload)
        self.assertEqual([r["date"] for r in rows], ["2024-01-02", "2024-01-03"])
        self.assertEqual(rows[1]["adj_close"], 2.4)

    def test_currency_bars_get_their_own_day(self):
        # Yahoo stamps currency bars at midnight London time in UTC and reports an offset of 0: 23:00 UTC the
        # day before in summer, 00:00 UTC in winter. Both must land on the bar's own day.
        payload = {"chart": {"result": [{
            "meta": {"gmtoffset": 0, "instrumentType": "CURRENCY"},
            # 2024-08-04 23:00 UTC (a Monday's bar), 2024-01-03 00:00 UTC, and a live quote on Sunday 2024-08-04 12:00 UTC
            "timestamp": [1722812400, 1704240000, 1722772800],
            "indicators": {"quote": [{"open": [1, 2, 3], "high": [1, 2, 3], "low": [1, 2, 3], "close": [1.5, 2.5, 3.5], "volume": [0, 0, 0]}]},
        }], "error": None}}
        rows = YahooChartProvider.parse(payload)
        self.assertEqual([r["date"] for r in rows], ["2024-08-05", "2024-01-03"])  # the weekend quote is dropped

    def test_parse_error_payload_raises(self):
        from backend.providers import ProviderError
        with self.assertRaises(ProviderError):
            YahooChartProvider.parse({"chart": {"error": {"code": "Not Found"}, "result": None}})


class DefaultTargetTest(unittest.TestCase):
    def test_with_holdings_adds_latest_report_company_symbols_only(self):
        import os
        import tempfile
        from backend.symbols import ALL_ETFS
        path = os.path.join(tempfile.mkdtemp(), "t.db")
        conn = db.connect(path)
        for sym in ("SPY", "7203.T", "AAPL", "OLD.T"):
            db.upsert_prices(conn, sym, [{"date": "2024-01-02", "adj_close": 1.0}])
        h = {"name": "n", "weight": 1.0, "source": "s"}
        db.save_holdings(conn, "EWJ", "2024-05-31", [{"ticker": "O", "yahoo_symbol": "OLD.T", **h}])  # older report: not refreshed
        db.save_holdings(conn, "EWJ", "2025-05-31", [{"ticker": "A", "yahoo_symbol": "7203.T", **h}, {"ticker": "B", "yahoo_symbol": None, **h}])
        db.save_holdings(conn, "SPY", "2025-05-31", [{"ticker": "C", "yahoo_symbol": "AAPL", **h}, {"ticker": "D", "yahoo_symbol": "SPY", **h}])
        conn.close()
        ran, real_run = [], fetch_history.run
        fetch_history.run = lambda symbols, start, end, db_path, *a, **k: ran.append(list(symbols)) or []
        try:
            fetch_history.main(["--db", path, "--symbols", "SPY", "EWJ", "--with-holdings"])
            fetch_history.main(["--db", path, "--symbols", "SPY"])
        finally:
            fetch_history.run = real_run
        self.assertEqual(ran[0], ["SPY", "EWJ", "7203.T", "AAPL"])  # SPY is an ETF: not added twice
        self.assertEqual(ran[1], ["SPY"])

    def test_env_overrides_default_for_scripts(self):
        import os
        from scripts import fetch_history
        old = os.environ.pop("AFTERSHOCK_DB", None)
        try:
            self.assertEqual(db.default_target(), str(db.DEFAULT_DB))
            os.environ["AFTERSHOCK_DB"] = "firestore://p"
            self.assertEqual(db.default_target(), "firestore://p")
            ran, real_run = [], fetch_history.run
            fetch_history.run = lambda symbols, start, end, db_path, *a, **k: ran.append(db_path) or []
            try:
                fetch_history.main(["--symbols", "X"])
            finally:
                fetch_history.run = real_run
            self.assertEqual(ran, ["firestore://p"])
        finally:
            os.environ.pop("AFTERSHOCK_DB", None)
            if old is not None:
                os.environ["AFTERSHOCK_DB"] = old


if __name__ == "__main__":
    unittest.main()
