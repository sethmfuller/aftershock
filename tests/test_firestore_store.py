import unittest

from backend import db
from backend.firestore_store import FirestoreStore


class FakeSnap:
    def __init__(self, id, data):
        self.id, self._data = id, data
        self.exists = data is not None

    def to_dict(self):
        return dict(self._data)


class FakeDoc:
    def __init__(self, coll, id):
        self.coll, self.id = coll, id

    def get(self):
        return FakeSnap(self.id, self.coll.docs.get(self.id))

    def set(self, data):
        self.coll.docs[self.id] = dict(data)

    def delete(self):
        self.coll.docs.pop(self.id, None)


class FakeColl:
    def __init__(self):
        self.docs = {}

    def document(self, id):
        return FakeDoc(self, id)

    def stream(self):
        return [FakeSnap(i, d) for i, d in self.docs.items()]

    def where(self, filter=None):
        assert filter.op_string == "=="
        out = FakeColl()
        out.docs = {i: d for i, d in self.docs.items() if d.get(filter.field_path) == filter.value}
        return out


class FakeClient:
    def __init__(self):
        self.colls = {}

    def collection(self, name):
        return self.colls.setdefault(name, FakeColl())

    def close(self):
        pass


def row(d, v):
    return {"date": d, "adj_close": v, "open": 1, "volume": 5}


class FirestoreStoreTest(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.s = FirestoreStore(client=self.client)

    def test_prices_merge_sort_and_overwrite(self):
        self.assertIsNone(self.s.last_date("X"))
        self.assertEqual(self.s.closes("X"), [])
        self.s.upsert_prices("X", [row("2024-01-03", 3.0), row("2024-01-02", 2.0)])
        self.s.upsert_prices("X", [row("2024-01-03", 3.5), row("2024-01-04", 4.0), row("2024-01-05", None)])
        self.assertEqual(self.s.closes("X"), [("2024-01-02", 2.0), ("2024-01-03", 3.5), ("2024-01-04", 4.0)])
        self.assertEqual(self.s.last_date("X"), "2024-01-04")
        self.assertEqual(self.s.symbols(), ["X"])
        # one document per symbol, only the two arrays stored
        self.assertEqual(set(self.client.colls["prices"].docs["X"]), {"dates", "adj_close"})

    def test_holdings_replace_and_order(self):
        base = {"name": "n", "source": "s"}
        self.s.replace_holdings("EWJ", [{"ticker": "A", "weight": 1.0, **base}, {"ticker": "B", "weight": 5.0, **base}])
        self.s.replace_holdings("EWJ", [{"ticker": "A", "weight": 1.0, **base}, {"ticker": "B", "weight": 5.0, **base},
                                        {"ticker": "C", "weight": 3.0, **base}])
        self.assertEqual([h["ticker"] for h in self.s.holdings("EWJ")], ["B", "C", "A"])
        self.assertEqual(len(self.s.holdings("EWJ", 2)), 2)
        self.assertEqual(self.s.holdings("EWJ")[0]["etf"], "EWJ")
        self.assertEqual(self.s.holdings("XXX"), [])
        self.assertEqual(self.s.holdings_etfs(), ["EWJ"])

    def test_holdings_kept_per_report_date(self):
        base = {"name": "n", "source": "s"}
        self.s.save_holdings("EWJ", "2024-05-31", [{"ticker": "A", "weight": 1.0, **base}])
        self.s.save_holdings("EWJ", "2025-05-31", [{"ticker": "B", "weight": 2.0, **base}, {"ticker": "C", "weight": 3.0, **base}])
        self.s.save_holdings("EWJ", "2024-05-31", [{"ticker": "A2", "weight": 1.5, **base}])  # replaces that date only
        self.s.save_holdings("EWY", "2024-05-31", [{"ticker": "Z", "weight": 9.0, **base}])
        self.assertEqual(self.s.holdings_dates("EWJ"), ["2024-05-31", "2025-05-31"])
        self.assertEqual([h["ticker"] for h in self.s.holdings("EWJ")], ["C", "B"])  # latest report by default
        self.assertEqual([h["ticker"] for h in self.s.holdings("EWJ", as_of="2024-05-31")], ["A2"])
        self.assertEqual(self.s.holdings("EWJ", as_of="2020-01-01"), [])
        reports = self.s.holdings_reports("EWJ")
        self.assertEqual({d: [h["ticker"] for h in r] for d, r in reports.items()},
                         {"2024-05-31": ["A2"], "2025-05-31": ["C", "B"]})
        self.assertEqual(self.s.holdings_etfs(), ["EWJ", "EWY"])
        self.s.replace_holdings("EWJ", [{"ticker": "N", "weight": 1.0, "as_of": "2026-01-31", **base}])
        self.assertEqual(self.s.holdings_dates("EWJ"), ["2026-01-31"])
        self.assertEqual(self.s.holdings_dates("EWY"), ["2024-05-31"])

    def test_explanation_roundtrip(self):
        self.assertIsNone(self.s.get_explanation("e1", "JP"))
        self.s.save_explanation("e1", "JP", {"hash": "h", "model": "m", "status": "ok", "label": "l",
                                              "text": "t", "cited_sources": [1]})
        got = self.s.get_explanation("e1", "JP")
        self.assertEqual((got["input_hash"], got["status"], got["cited_sources"]), ("h", "ok", "[1]"))
        self.assertTrue(got["created_at"].endswith("Z"))

    def test_log_fetch(self):
        self.s.log_fetch("X", "yahoo", 3, "ok")
        self.assertEqual(len(self.client.colls["fetch_log"].docs), 1)

    def test_module_functions_delegate_and_migration_copies(self):
        from scripts import migrate_to_firestore as mig
        src = db.connect(":memory:")
        db.upsert_prices(src, "X", [row("2024-01-02", 2.0), row("2024-01-03", 3.0)])
        db.replace_holdings(src, "EWJ", [{"ticker": "A", "name": "n", "weight": 2.0, "source": "s"}])
        db.save_explanation(src, "e1", "JP", {"hash": "h", "model": "m", "status": "ok", "text": "t",
                                               "created_at": "2026-01-01T00:00:00Z"})
        counts = mig.migrate(src, self.s, out=lambda *_: None)
        self.assertEqual(counts, {"symbols": 1, "price_rows": 2, "holdings_funds": 1, "holdings_reports": 1,
                                  "holdings_rows": 1, "explanations": 1})
        self.assertEqual(db.closes(self.s, "X"), db.closes(src, "X"))
        self.assertEqual(db.holdings(self.s, "EWJ")[0]["weight"], 2.0)
        self.assertEqual(db.get_explanation(self.s, "e1", "JP")["created_at"], "2026-01-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
