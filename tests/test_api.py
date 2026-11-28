import os
import tempfile
import unittest

from backend import db
from backend.symbols import COUNTRIES


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
        except Exception:
            raise unittest.SkipTest("fastapi not installed")
        cls.tmp = tempfile.mkdtemp()
        path = os.path.join(cls.tmp, "t.db")
        conn = db.connect(path)
        import datetime, math
        start = datetime.date(2019, 1, 1)
        for i, (_, _, etf) in enumerate(COUNTRIES):
            rows, price = [], 100.0
            for d in range(2200):
                day = start + datetime.timedelta(days=d)
                if day.weekday() >= 5:
                    continue
                price *= 1 + 0.01 * math.sin(d * (i + 1))
                rows.append({"date": day.isoformat(), "adj_close": price})
            db.upsert_prices(conn, etf, rows)
        db.replace_holdings(conn, "EWJ", [
            {"ticker": "T1", "name": "Test Co", "weight": 10.0, "yahoo_symbol": "T1", "as_of": "2024-01-01", "source": "test"}])
        db.upsert_prices(conn, "T1", rows)
        conn.close()
        os.environ["AFTERSHOCK_DB"] = path
        from backend import api
        api._series.cache_clear()
        api._compute.cache_clear()
        api._holdings_data.cache_clear()
        cls.client = TestClient(api.app)

    def test_events_list(self):
        r = self.client.get("/api/events")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 8)
        self.assertGreater(r.json()[0]["date"], r.json()[-1]["date"])
        for e in r.json():
            lf = e["largest_fall"]
            self.assertEqual(lf is None, e["fell"] == 0)
            if lf:
                self.assertLess(lf["move"], 0)

    def test_event_detail(self):
        r = self.client.get("/api/events/e1").json()
        self.assertEqual(len(r["countries"]), 23)
        self.assertEqual(len(r["countries"][0]["moves"]), 4)
        self.assertTrue(r["world_trace"])
        self.assertTrue(r["sources"])
        self.assertTrue(all(not x["checked"] and x["url"].startswith("https://") for x in r["sources"]))

    def test_country_and_404s(self):
        r = self.client.get("/api/events/e1/countries/jp")
        self.assertEqual(r.status_code, 200)
        us = self.client.get("/api/events/e1/countries/US").json()["contributors"]
        self.assertEqual(us["status"], "unavailable")
        jp = self.client.get("/api/events/e1/countries/JP").json()["contributors"]
        self.assertEqual(jp["status"], "ok")
        self.assertEqual(len(jp["by_window"]), 4)
        self.assertEqual(jp["by_window"][0][0]["ticker"], "T1")
        self.assertEqual(self.client.get("/api/events/zz").status_code, 404)
        self.assertEqual(self.client.get("/api/events/e1/countries/XX").status_code, 404)


if __name__ == "__main__":
    unittest.main()
