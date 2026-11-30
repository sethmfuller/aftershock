import os
import tempfile
import unittest

from backend import db
from backend.events import EVENTS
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
        for as_of, weight in (("2020-01-01", 7.0), ("2022-06-30", 5.0)):  # older reports of the same fund
            db.save_holdings(conn, "EWJ", as_of, [
                {"ticker": "T1", "name": "Test Co", "weight": weight, "yahoo_symbol": "T1", "source": "test"}])
        db.upsert_prices(conn, "T1", rows)
        # JPY=X is yen per dollar and rises 1% a day, so the yen weakens; EURUSD=X is dollars per euro and rises
        # 1% a day, so the euro strengthens. CAD has no history loaded.
        fx = {"JPY=X": [], "EURUSD=X": []}
        for d in range(2200):
            day = start + datetime.timedelta(days=d)
            if day.weekday() < 5:
                for sym in fx:
                    fx[sym].append({"date": day.isoformat(), "adj_close": 100.0 * 1.01 ** len(fx[sym])})
        for sym, r in fx.items():
            db.upsert_prices(conn, sym, r)
        conn.close()
        os.environ["AFTERSHOCK_DB"] = path
        from backend import api
        api._series.cache_clear()
        api._compute.cache_clear()
        api._holdings_data.cache_clear()
        api._fx_series.cache_clear()
        cls.client = TestClient(api.app)

    def test_events_list(self):
        r = self.client.get("/api/events")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), len(EVENTS))
        self.assertGreater(r.json()[0]["date"], r.json()[-1]["date"])
        for e in r.json():
            lf = e["largest_fall"]
            self.assertEqual(lf is None, e["fell"] == 0)
            if lf:
                self.assertLess(lf["move"], 0)

    def test_each_event_uses_the_report_before_it(self):
        def jp(event):
            c = self.client.get("/api/events/%s/countries/JP" % event).json()["contributors"]
            return c["status"], c["by_window"][0][0]["weight"], c["as_of"], c["detail"]
        self.assertEqual(jp("e5")[:3], ("ok", 7.0, "2020-01-01"))   # 2020-03-11
        self.assertEqual(jp("e3")[:3], ("ok", 5.0, "2022-06-30"))   # 2022-09-23
        status, weight, as_of, detail = jp("e1")                       # 2024-08-05
        self.assertEqual((status, weight, as_of), ("ok", 10.0, "2024-01-01"))
        self.assertIn("2024-01-01, 7 months before the event", detail)

    def test_event_detail(self):
        r = self.client.get("/api/events/e1").json()
        self.assertEqual(len(r["countries"]), 23)
        self.assertEqual(len(r["countries"][0]["moves"]), 4)
        self.assertTrue(r["world_trace"])
        self.assertTrue(r["sources"])
        self.assertTrue(all(x["checked"] is True and x["url"].startswith("https://") for x in r["sources"]))

    # Events added by Claude from news searches that the owner has not yet verified. Remove an id
    # from this set (and set checked=True on its sources) once the owner has opened the links.
    UNVERIFIED_EVENTS = {"e12", "e13"}

    def test_every_event_has_only_checked_sources(self):
        from backend.events import EVENTS, SOURCES
        for e in EVENTS:
            self.assertTrue(SOURCES[e["id"]], e["id"])
            flags = {x["checked"] for x in SOURCES[e["id"]]}
            # Unverified events must have no checked source; every other event has only checked ones.
            self.assertEqual(flags, {False} if e["id"] in self.UNVERIFIED_EVENTS else {True}, e["id"])

    def test_every_event_has_an_epicentre(self):
        from backend.events import EPICENTRES, EVENTS
        for e in EVENTS:
            p = EPICENTRES[e["id"]]
            self.assertTrue(p["place"], e["id"])
            self.assertTrue(-90 <= p["lat"] <= 90 and -180 <= p["lon"] <= 180, e["id"])
            self.assertIs(type(p["checked"]), bool, e["id"])
        r = self.client.get("/api/events/e1").json()
        self.assertEqual(r["epicentre"]["place"], EPICENTRES["e1"]["place"])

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

    def test_currency_moves_are_dollars_per_unit(self):
        get = lambda code: self.client.get("/api/events/e1/countries/%s" % code).json()["currency"]
        jp, de = get("JP"), get("DE")
        self.assertEqual((jp["status"], jp["code"], len(jp["moves"]), len(jp["z"])), ("ok", "JPY", 4, 4))
        self.assertLess(jp["moves"][0], 0)    # yen per dollar rose, so the yen fell against the dollar
        self.assertGreater(de["moves"][0], 0)  # dollars per euro rose, so the euro rose
        self.assertAlmostEqual(de["moves"][0], 1.0, places=6)
        self.assertAlmostEqual(jp["moves"][0], (1 / 1.01 - 1) * 100, places=6)
        self.assertEqual(get("US")["status"], "none")
        self.assertEqual(get("CA")["status"], "unavailable")
        self.assertEqual(get("FR")["code"], "EUR")  # the euro countries share one pair

    def test_static_export_matches_api(self):
        import json
        from pathlib import Path
        from scripts import export_static
        out = Path(tempfile.mkdtemp()) / "data"
        n_events, n_countries = export_static.export(out)
        self.assertEqual(n_events, len(EVENTS))
        self.assertEqual(n_countries, len(EVENTS) * 23)
        read = lambda *p: json.loads(out.joinpath(*p).read_text())
        self.assertEqual(read("events.json"), self.client.get("/api/events").json())
        self.assertEqual(read("events", "e1.json"), self.client.get("/api/events/e1").json())
        self.assertEqual(read("events", "e1", "JP.json"), self.client.get("/api/events/e1/countries/JP").json())

    def test_static_export_no_holdings(self):
        import json
        from pathlib import Path
        from scripts import export_static
        out = Path(tempfile.mkdtemp()) / "data"
        export_static.export(out, holdings=False)
        jp = json.loads((out / "events" / "e1" / "JP.json").read_text())
        self.assertEqual(jp["contributors"]["status"], "hidden")
        self.assertNotIn("by_window", jp["contributors"])
        # countries without holdings are unchanged
        us = json.loads((out / "events" / "e1" / "US.json").read_text())
        self.assertEqual(us["contributors"]["status"], "unavailable")

    def test_hidden_holdings_also_hide_explanation(self):
        from backend import api, db, explain
        full = api._compute("e1")
        country = next(c for c in full["countries"] if c["code"] == "JP")
        contrib = api._contributors(country["etf"], full["date"])
        evidence = explain.build_evidence(full, country, contrib)
        conn = db.connect(os.environ["AFTERSHOCK_DB"])
        try:
            self.assertTrue(evidence["biggest_contributors"])
            db.save_explanation(conn, "e1", "JP", {
                "hash": explain.evidence_hash(evidence, "m"), "model": "m", "status": "ok",
                "label": "Likely", "text": "Some text.", "cited_sources": []})
        finally:
            conn.close()
        self.assertEqual(api.reaction_payload("e1", "JP")["explanation"]["status"], "ok")
        self.assertEqual(api.reaction_payload("e1", "JP", holdings=False)["explanation"]["status"], "hidden")


if __name__ == "__main__":
    unittest.main()
