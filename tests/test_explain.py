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

    def test_small_invented_measurement_rejected(self):
        # Whole numbers up to 31 used to be exempt, so "fell 8%" slipped through.
        for text in ("Japan fell 8% on the day.", "Japan fell 5 percent.", "The move was 3 times normal.",
                     "Mitsubishi UFJ took off 2 points."):
            r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": text})
            self.assertEqual(r["status"], "rejected", text)

    def test_small_whole_counts_still_allowed(self):
        r = self.run_one({"label": "no clear cause", "cited_sources": [],
                          "text": "Japan fell 1.9% on Aug 5, one of 3 Asian markets to fall. The evidence does not say why."})
        self.assertEqual(r["status"], "ok", r["problems"])

    def test_wrong_direction_rejected(self):
        for text in ("Japan rose 1.9% on the day.", "Japan gained 1.89%.", "Japan moved +1.9%.",
                     "Japan fell 1.9%. Mitsubishi UFJ rose 17.8%."):
            r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": text})
            self.assertEqual(r["status"], "rejected", text)
            self.assertTrue(any("wrong direction" in p for p in r["problems"]), (text, r["problems"]))

    def test_direction_uses_nearest_word(self):
        ev = dict(COUNTRY, moves=[1.5, 0, 0, 0], z=[1.2, 0, 0, 0])
        r = explain.explain(FakeClient({"label": "no clear cause", "cited_sources": [],
                                        "text": "Although Mitsubishi UFJ fell 17.8%, Japan rose 1.5%, 1.2 times its normal swing."}),
                            EVENT, ev, CONTRIB)
        self.assertEqual(r["status"], "ok", r["problems"])

    def test_number_after_capitalised_word_still_checked(self):
        r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": "Taiwan 12.3 points lower."})
        self.assertEqual(r["status"], "rejected")
        r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": "On Aug 12.3 percent fell."})
        self.assertEqual(r["status"], "rejected")

    def test_cut_off_answer_rejected(self):
        r = self.run_one({"label": "no clear cause", "cited_sources": [], "text": "x"}, stop="max_tokens")
        self.assertEqual(r["status"], "rejected")
        self.assertIn("cut off", r["problems"][0])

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
        self.assertEqual(kw["output_config"]["effort"], "medium")
        self.assertGreaterEqual(kw["max_tokens"], 16000)
        self.assertNotIn("temperature", kw)

    def test_hash_changes_with_evidence(self):
        a = explain.evidence_hash(explain.build_evidence(EVENT, COUNTRY, CONTRIB), "m")
        c2 = dict(COUNTRY, moves=[-2.0, 0, 0, 0])
        self.assertNotEqual(a, explain.evidence_hash(explain.build_evidence(EVENT, c2, CONTRIB), "m"))


if __name__ == "__main__":
    unittest.main()


class ImportAnswersTest(unittest.TestCase):
    """scripts/generate_explanations.py --from-file: hand-written answers get the same checks as API answers."""

    def run_import(self, answers):
        import tempfile
        from unittest import mock
        from backend import db
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        import generate_explanations as g
        tmp = Path(tempfile.mkdtemp())
        f = tmp / "answers.json"
        f.write_text(json.dumps(answers))
        conn = db.connect(str(tmp / "t.db"))
        full, c = {**EVENT, "id": "e1"}, {**COUNTRY, "code": "JP"}
        with mock.patch.object(g, "targets", return_value=[(full, c)]), \
                mock.patch.object(g.api, "_contributors", return_value=CONTRIB):
            bad = g.import_answers(str(f), conn)
        return bad, db.get_explanation(conn, "e1", "JP")

    def test_good_answer_stored_as_ok_under_session_model(self):
        bad, row = self.run_import([{"event": "e1", "country": "JP", "label": "possible cause", "cited_sources": [0],
                                     "text": "Japan fell 1.9% on the day, 1.9 times its normal swing of 1.0%."}])
        self.assertEqual(bad, 0)
        self.assertEqual((row["status"], row["model"]), ("ok", "claude-code-session"))

    def test_invented_number_stored_as_rejected(self):
        bad, row = self.run_import([{"event": "e1", "country": "JP", "label": "no clear cause", "cited_sources": [],
                                     "text": "Japan fell 12.4% on the day."}])
        self.assertEqual(bad, 1)
        self.assertEqual(row["status"], "rejected")

    def test_unknown_country_skipped(self):
        bad, row = self.run_import([{"event": "e1", "country": "ZZ", "label": "no clear cause", "cited_sources": [],
                                     "text": "x"}])
        self.assertEqual(bad, 1)
        self.assertIsNone(row)
