import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import explain  # noqa: E402

EVENT = {"title": "Test event", "date": "2024-08-05", "note": None,
         "sources": [{"outlet": "A", "title": "Markets fall as the yen jumps", "date": None},
                     {"outlet": "B", "title": "Other", "date": None}]}
COUNTRY = {"name": "Japan", "etf": "EWJ", "vol": 1.01, "moves": [-1.89, -2.4, 1.7, 8.5], "z": [-1.87, -1.7, 0.7, 1.8]}
CONTRIB = {"status": "ok", "detail": "caveat", "by_window": [[
    {"name": "MITSUBISHI UFJ", "weight": 4.38, "move": -17.8, "contribution": -0.78}], [], [], []]}


class FakeClient:
    def __init__(self, payload, stop="end_turn"):
        self.payload, self.stop, self.calls = payload, stop, []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text=json.dumps(self.payload))])


class ExplainTest(unittest.TestCase):
    def run_one(self, payload, stop="end_turn"):
        return explain.explain(FakeClient(payload, stop), EVENT, COUNTRY, CONTRIB)

    def test_evidence_contains_only_expected_things(self):
        ev = explain.build_evidence(EVENT, COUNTRY, CONTRIB)
        self.assertEqual(ev["move_percent"], -1.89)
        self.assertEqual(ev["times_normal_daily_swing"], -1.9)
        self.assertEqual(ev["biggest_contributors"][0]["contribution_points"], -0.78)
        self.assertEqual([s["index"] for s in ev["sources"]], [0, 1])

    def test_good_answer_accepted(self):
        r = self.run_one({"label": "possible cause", "cited_sources": [0],
                          "text": "Japan fell 1.9% on the day, 1.9 times its normal swing of 1.0%. Mitsubishi UFJ fell 17.8%, contributing 0.78 points."})
        self.assertEqual(r["status"], "ok", r["problems"])

    def test_invented_number_rejected(self):
        r = self.run_one({"label": "possible cause", "cited_sources": [0], "text": "Japan fell 12.4% as the yen jumped."})
        self.assertEqual(r["status"], "rejected")
        self.assertTrue(any("12.4" in p for p in r["problems"]))

    def test_cause_without_source_rejected(self):
        r = self.run_one({"label": "likely cause", "cited_sources": [], "text": "Japan fell 1.9%."})
        self.assertEqual(r["status"], "rejected")

    def test_bad_source_index_rejected(self):
        r = self.run_one({"label": "possible cause", "cited_sources": [5], "text": "Japan fell 1.9%."})
        self.assertEqual(r["status"], "rejected")

    def test_no_clear_cause_ok_without_sources(self):
        r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": "Japan fell 1.9%; the evidence does not say why."})
        self.assertEqual(r["status"], "ok", r["problems"])

    def test_refusal_and_bad_json_rejected(self):
        self.assertEqual(self.run_one({"x": 1}, stop="refusal")["status"], "rejected")
        client = FakeClient({})
        client.create = lambda **kw: SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="not json")])
        self.assertEqual(explain.explain(client, EVENT, COUNTRY, CONTRIB)["status"], "rejected")

    def test_request_shape(self):
        c = FakeClient({"label": "no clear cause", "cited_sources": [], "text": "x"})
        explain.explain(c, EVENT, COUNTRY, CONTRIB)
        kw = c.calls[0]
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertEqual(kw["output_config"]["format"]["type"], "json_schema")
        self.assertNotIn("temperature", kw)

    def test_hash_changes_with_evidence(self):
        a = explain.evidence_hash(explain.build_evidence(EVENT, COUNTRY, CONTRIB), "m")
        c2 = dict(COUNTRY, moves=[-2.0, 0, 0, 0])
        self.assertNotEqual(a, explain.evidence_hash(explain.build_evidence(EVENT, c2, CONTRIB), "m"))


if __name__ == "__main__":
    unittest.main()
