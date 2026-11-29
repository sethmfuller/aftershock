import os
import tempfile
import unittest
import zipfile

from backend import db, figi, nport
from scripts import import_nport

SUB = ["ACCESSION_NUMBER", "FILING_DATE", "FILE_NUM", "SUB_TYPE", "REPORT_ENDING_PERIOD", "REPORT_DATE", "IS_LAST_FILING"]
INFO = ["ACCESSION_NUMBER", "SERIES_NAME", "SERIES_ID"]
HOLD = ["ACCESSION_NUMBER", "HOLDING_ID", "ISSUER_NAME", "ISSUER_CUSIP", "PERCENTAGE", "ASSET_CAT", "PAYOFF_PROFILE"]
IDS = ["HOLDING_ID", "IDENTIFIERS_ID", "IDENTIFIER_ISIN", "IDENTIFIER_TICKER"]


def tsv(cols, rows):
    return "\n".join(["\t".join(cols)] + ["\t".join(r.get(c, "") for c in cols) for r in rows]) + "\n"


def sub(acc, report, filed):
    return {"ACCESSION_NUMBER": acc, "SUB_TYPE": "NPORT-P", "REPORT_DATE": report, "FILING_DATE": filed}


def make_tables():
    jp, kr = nport.FUNDS["EWJ"][0], nport.FUNDS["EWY"][0]
    return {
        "SUBMISSION": tsv(SUB, [sub("A1", "30-APR-2026", "27-JUN-2026"), sub("A2", "31-MAY-2026", "27-JUL-2026"),
                                sub("A3", "31-MAY-2026", "28-JUL-2026"), sub("A9", "31-MAY-2026", "27-JUL-2026")]),
        "FUND_REPORTED_INFO": tsv(INFO, [
            {"ACCESSION_NUMBER": "A1", "SERIES_NAME": "iShares MSCI Japan ETF", "SERIES_ID": jp},
            {"ACCESSION_NUMBER": "A2", "SERIES_NAME": "iShares MSCI Japan ETF", "SERIES_ID": jp},
            {"ACCESSION_NUMBER": "A3", "SERIES_NAME": "iShares MSCI South Korea ETF", "SERIES_ID": kr},
            {"ACCESSION_NUMBER": "A9", "SERIES_NAME": "Some Other Fund", "SERIES_ID": "S000000001"}]),
        "FUND_REPORTED_HOLDING": tsv(HOLD, [
            {"ACCESSION_NUMBER": "A1", "HOLDING_ID": "1", "ISSUER_NAME": "OLD REPORT", "PERCENTAGE": "50", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "2", "ISSUER_NAME": "Toyota", "ISSUER_CUSIP": "N/A", "PERCENTAGE": "3.5", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "3", "ISSUER_NAME": "Sony", "ISSUER_CUSIP": "N/A", "PERCENTAGE": "2.5", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "4", "ISSUER_NAME": "Sony second lot", "ISSUER_CUSIP": "N/A", "PERCENTAGE": "0.5", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "5", "ISSUER_NAME": "Cash", "PERCENTAGE": "0.4", "ASSET_CAT": "STIV", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "6", "ISSUER_NAME": "Future", "PERCENTAGE": "0.1", "ASSET_CAT": "DE", "PAYOFF_PROFILE": "N/A"},
            {"ACCESSION_NUMBER": "A2", "HOLDING_ID": "7", "ISSUER_NAME": "No Isin Co", "ISSUER_CUSIP": "123456789", "PERCENTAGE": "0.2", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A3", "HOLDING_ID": "8", "ISSUER_NAME": "Samsung", "ISSUER_CUSIP": "N/A", "PERCENTAGE": "23.9", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"},
            {"ACCESSION_NUMBER": "A9", "HOLDING_ID": "9", "ISSUER_NAME": "Other", "PERCENTAGE": "9", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"}]),
        "IDENTIFIERS": tsv(IDS, [
            {"HOLDING_ID": "1", "IDENTIFIERS_ID": "1", "IDENTIFIER_ISIN": "JP0000000000"},
            {"HOLDING_ID": "2", "IDENTIFIERS_ID": "2", "IDENTIFIER_ISIN": "JP3633400001"},
            {"HOLDING_ID": "3", "IDENTIFIERS_ID": "3", "IDENTIFIER_ISIN": "JP3435000009"},
            {"HOLDING_ID": "4", "IDENTIFIERS_ID": "4", "IDENTIFIER_ISIN": "JP3435000009"},
            {"HOLDING_ID": "8", "IDENTIFIERS_ID": "5", "IDENTIFIER_ISIN": "KR7005930003"}]),
    }


def write_folder(tables):
    d = tempfile.mkdtemp()
    for name, text in tables.items():
        with open(os.path.join(d, name + ".tsv"), "w", encoding="utf-8") as f:
            f.write(text)
    return d


def write_zip(tables):
    p = os.path.join(tempfile.mkdtemp(), "x_nport.zip")
    with zipfile.ZipFile(p, "w") as z:
        for name, text in tables.items():
            z.writestr(name + ".tsv", text)
    return p


class ReadTest(unittest.TestCase):
    def check(self, path):
        got = nport.read_holdings(path, ["EWJ", "EWY", "EWT"])
        self.assertEqual(sorted(got), ["EWJ", "EWY"])  # EWT has no filing in this data set
        jp = got["EWJ"]
        self.assertEqual((jp["as_of"], jp["filed"], jp["accession"]), ("2026-05-31", "2026-07-27", "A2"))
        self.assertEqual([r["name"] for r in jp["rows"]], ["Toyota", "Sony", "No Isin Co"])  # sorted, equities only
        sony = jp["rows"][1]
        self.assertAlmostEqual(sony["weight"], 3.0)  # two lines with the same ISIN are added together
        self.assertEqual(jp["rows"][0]["isin"], "JP3633400001")
        self.assertEqual(jp["rows"][2]["id"], "123456789")  # no ISIN: falls back to the CUSIP
        self.assertIsNone(jp["rows"][2]["isin"])
        self.assertEqual(got["EWY"]["rows"][0]["id"], "KR7005930003")

    def test_folder(self):
        self.check(write_folder(make_tables()))

    def test_zip(self):
        self.check(write_zip(make_tables()))

    def test_latest_filing_wins_on_same_report_date(self):
        t = make_tables()
        t["SUBMISSION"] = tsv(SUB, [sub("A1", "30-APR-2026", "27-JUN-2026"), sub("A2", "31-MAY-2026", "27-JUL-2026"),
                                    sub("A3", "31-MAY-2026", "28-JUL-2026"), sub("A9", "31-MAY-2026", "27-JUL-2026"),
                                    sub("A4", "31-MAY-2026", "30-JUL-2026")])
        t["FUND_REPORTED_INFO"] += tsv(INFO, [{"ACCESSION_NUMBER": "A4", "SERIES_NAME": "iShares MSCI Japan ETF", "SERIES_ID": nport.FUNDS["EWJ"][0]}]).split("\n", 1)[1]
        t["FUND_REPORTED_HOLDING"] += tsv(HOLD, [{"ACCESSION_NUMBER": "A4", "HOLDING_ID": "20", "ISSUER_NAME": "Amended", "PERCENTAGE": "7", "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"}]).split("\n", 1)[1]
        got = nport.read_holdings(write_folder(t), ["EWJ"])
        self.assertEqual(got["EWJ"]["accession"], "A4")
        self.assertEqual([r["name"] for r in got["EWJ"]["rows"]], ["Amended"])

    def test_read_reports_returns_every_report_oldest_first(self):
        got = nport.read_reports(write_folder(make_tables()), ["EWJ", "EWY"])
        self.assertEqual([(r["as_of"], r["accession"]) for r in got["EWJ"]], [("2026-04-30", "A1"), ("2026-05-31", "A2")])
        self.assertEqual([r["as_of"] for r in got["EWY"]], ["2026-05-31"])
        self.assertEqual(got["EWJ"][0]["rows"][0]["name"], "OLD REPORT")

    def test_parse_date(self):
        self.assertEqual(nport.parse_date("31-MAY-2026"), "2026-05-31")
        self.assertIsNone(nport.parse_date(""))
        self.assertIsNone(nport.parse_date("2026-05-31"))

    def test_fund_table_is_consistent(self):
        from backend.symbols import ALL_ETFS
        self.assertEqual(sorted(nport.FUNDS), sorted(ALL_ETFS))
        self.assertEqual(len({v[0] for v in nport.FUNDS.values()}), len(nport.FUNDS))  # distinct series
        for etf, (sid, name, codes) in nport.FUNDS.items():
            self.assertTrue(sid.startswith("S0") and codes, etf)
            self.assertTrue(all(c in figi.YAHOO_SUFFIX for c in codes), etf)


class FigiTest(unittest.TestCase):
    def test_yahoo_symbol(self):
        self.assertEqual(figi.yahoo_symbol("7203", "JT"), "7203.T")
        self.assertEqual(figi.yahoo_symbol("005930", "KS"), "005930.KS")
        self.assertEqual(figi.yahoo_symbol("700", "HK"), "0700.HK")
        self.assertEqual(figi.yahoo_symbol("BRK/B", "US"), "BRK-B")
        self.assertEqual(figi.yahoo_symbol("BP/", "LN"), "BP.L")
        self.assertEqual(figi.yahoo_symbol("WALMEX*", "MM"), "WALMEX.MX")
        self.assertEqual(figi.yahoo_symbol("PE&OLES*", "MM"), "PE&OLES.MX")
        self.assertEqual(figi.yahoo_symbol("2330", figi.TAIWAN), "2330.TW")
        self.assertIsNone(figi.yahoo_symbol("X", "ZZ"))
        self.assertIsNone(figi.yahoo_symbol("", "US"))

    def test_alternatives(self):
        self.assertEqual(figi.alternatives("VOLVB.ST"), ["VOLV-B.ST"])
        self.assertEqual(figi.alternatives("ATCOA.ST"), ["ATCO-A.ST"])
        self.assertEqual(figi.alternatives("VOLV-B.ST"), [])
        self.assertEqual(figi.alternatives("AB.ST"), [])
        self.assertEqual(figi.alternatives("7203.T"), [])
        self.assertEqual(figi.alternatives("NOSUFFIX"), [])

    def test_pick_listing_prefers_order_and_type(self):
        d = [{"exchCode": "US", "ticker": "TOYOF", "securityType": "Common Stock", "marketSector": "Equity"},
             {"exchCode": "JT", "ticker": "7203", "securityType": "Common Stock", "marketSector": "Equity"},
             {"exchCode": "KQ", "ticker": "9", "securityType": "Common Stock", "marketSector": "Equity"},
             {"exchCode": "KS", "ticker": "8", "securityType": "Preference", "marketSector": "Equity"}]
        self.assertEqual(figi.pick_listing(d, ["JT"])["ticker"], "7203")
        self.assertEqual(figi.pick_listing(d, ["KS", "KQ"])["ticker"], "9")  # common stock on KQ beats a preference share on KS
        self.assertEqual(figi.pick_listing(d[:2] + d[3:], ["KS"])["ticker"], "8")  # a preference share is used when there is no common
        self.assertIsNone(figi.pick_listing(d, ["LN"]))
        self.assertIsNone(figi.pick_listing(None, ["JT"]))

    def test_map_isins_batches_and_dedupes(self):
        calls = []

        def post(jobs):
            calls.append([j["idValue"] for j in jobs])
            return [{"data": [{"exchCode": "JT", "ticker": v[-4:], "securityType": "Common Stock", "marketSector": "Equity"}]}
                    if v != "JP_NONE" else {"warning": "No identifier found."} for v in calls[-1]]

        reqs = [("JP%010d" % i, ["JT"]) for i in range(12)] + [("JP%010d" % 3, ["JT"]), ("JP_NONE", ["JT"])]
        res = figi.map_isins(reqs, post=post, pause=0, out=lambda *_: None)
        self.assertEqual([len(c) for c in calls], [10, 3])  # 13 unique ISINs, 10 per request
        self.assertEqual(len(res), 12)
        self.assertNotIn("JP_NONE", res)
        self.assertEqual(res["JP0000000003"], ("0003.T", "JT"))


class ImportTest(unittest.TestCase):
    def test_import_stores_top_n_mapped_and_labels_source(self):
        path = write_folder(make_tables())
        target = os.path.join(tempfile.mkdtemp(), "t.db")

        def post(jobs):
            return [{"data": [{"exchCode": "JT" if v.startswith("JP") else "KS", "ticker": "7203" if v.startswith("JP") else "005930",
                               "securityType": "Common Stock", "marketSector": "Equity"}]} for v in (j["idValue"] for j in jobs)]

        stored = import_nport.run(path, ["EWJ", "EWY", "EWT"], 1, target, post=post, out=lambda *_: None)
        self.assertEqual(stored, {"EWJ": 2, "EWY": 1})  # EWJ has two reports (April and May)
        conn = db.connect(target)
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["2026-04-30", "2026-05-31"])
        self.assertEqual([r["name"] for r in db.holdings(conn, "EWJ", as_of="2026-04-30")], ["OLD REPORT"])
        rows = db.holdings(conn, "EWJ")
        self.assertEqual([r["name"] for r in rows], ["Toyota", "Sony", "No Isin Co"])
        self.assertEqual(rows[0]["yahoo_symbol"], "7203.T")  # top 1 only
        self.assertEqual(rows[0]["exchange"], "JT")
        self.assertEqual(rows[0]["ticker"], "JP3633400001")
        self.assertIsNone(rows[1]["yahoo_symbol"])
        self.assertEqual(rows[0]["as_of"], "2026-05-31")
        self.assertIn("SEC Form N-PORT", rows[0]["source"])
        self.assertIn("A2", rows[0]["source"])

    def test_fetch_prices_keeps_only_symbols_with_prices_and_tries_alternatives(self):
        from backend.providers import ProviderError
        path = write_folder(make_tables())
        target = os.path.join(tempfile.mkdtemp(), "t.db")

        def post(jobs):
            tick = {"JP3633400001": ("JT", "7203"), "JP3435000009": ("JT", "6758B")}
            out = []
            for j in jobs:
                ex, t = tick.get(j["idValue"], ("JT", "9999"))
                out.append({"data": [{"exchCode": ex, "ticker": t, "securityType": "Common Stock", "marketSector": "Equity"}]})
            return out

        class Prov:
            name = "fake"
            asked = []

            def fetch_daily(self, sym, start, end):
                self.asked.append(sym)
                if sym in ("7203.T", "9999.T"):
                    raise ProviderError("HTTP Error 404: Not Found")
                return [{"date": "2024-01-02", "adj_close": 1.0}]

        # EWJ top 3 = Toyota (404: dropped), Sony (6758B.T is not a .ST symbol: fine), No Isin Co (no ISIN: no symbol)
        import_nport.run(path, ["EWJ"], 3, target, post=post, fetch_prices=Prov(), out=lambda *_: None)
        rows = {r["name"]: r for r in db.holdings(db.connect(target), "EWJ")}
        self.assertIsNone(rows["Toyota"]["yahoo_symbol"])   # no prices: not stored as a symbol
        self.assertEqual(rows["Sony"]["yahoo_symbol"], "6758B.T")
        self.assertIsNone(rows["No Isin Co"]["yahoo_symbol"])
        self.assertTrue(db.closes(db.connect(target), "6758B.T"))

    def test_fetch_company_prices_uses_swedish_alternative(self):
        from backend.providers import ProviderError

        class Prov:
            def fetch_daily(self, sym, start, end):
                if sym == "VOLVB.ST":
                    raise ProviderError("HTTP Error 404: Not Found")
                return [{"date": "2024-01-02", "adj_close": 1.0}]

        conn = db.connect(":memory:")
        res = import_nport.fetch_company_prices(conn, {"VOLVB.ST", "NOPE.T"}, Prov(), out=lambda *_: None, pause=0)
        self.assertEqual(res, {"VOLVB.ST": "VOLV-B.ST", "NOPE.T": "NOPE.T"})
        self.assertTrue(db.closes(conn, "VOLV-B.ST"))

    def test_several_data_sets_keep_every_date_and_the_later_filing_wins(self):
        def one_report(acc, report, filed, name, weight, isin):
            return {
                "SUBMISSION": tsv(SUB, [sub(acc, report, filed)]),
                "FUND_REPORTED_INFO": tsv(INFO, [{"ACCESSION_NUMBER": acc, "SERIES_NAME": "iShares MSCI Japan ETF", "SERIES_ID": nport.FUNDS["EWJ"][0]}]),
                "FUND_REPORTED_HOLDING": tsv(HOLD, [{"ACCESSION_NUMBER": acc, "HOLDING_ID": "1", "ISSUER_NAME": name, "PERCENTAGE": weight,
                                                     "ASSET_CAT": "EC", "PAYOFF_PROFILE": "Long"}]),
                "IDENTIFIERS": tsv(IDS, [{"HOLDING_ID": "1", "IDENTIFIERS_ID": "1", "IDENTIFIER_ISIN": isin}])}
        sets = [write_folder(one_report("B1", "31-MAY-2024", "27-JUL-2024", "May 2024", "4", "JP0000000001")),
                write_folder(one_report("B2", "31-AUG-2024", "27-OCT-2024", "Aug 2024", "5", "JP0000000002")),
                write_folder(one_report("B3", "31-MAY-2024", "01-DEC-2024", "May 2024 amended", "6", "JP0000000001"))]
        target = os.path.join(tempfile.mkdtemp(), "t.db")
        asked = []

        def post(jobs):
            asked.extend(j["idValue"] for j in jobs)
            return [{"data": [{"exchCode": "JT", "ticker": "7203", "securityType": "Common Stock", "marketSector": "Equity"}]} for _ in jobs]

        stored = import_nport.run(sets, ["EWJ"], 1, target, post=post, out=lambda *_: None)
        self.assertEqual(stored, {"EWJ": 2})  # the amendment replaces the May report; August stays
        self.assertEqual(sorted(asked), ["JP0000000001", "JP0000000002"])  # each ISIN mapped once
        conn = db.connect(target)
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["2024-05-31", "2024-08-31"])
        self.assertEqual(db.holdings(conn, "EWJ", as_of="2024-05-31")[0]["name"], "May 2024 amended")
        # importing one data set again replaces only its own dates
        import_nport.run(sets[1], ["EWJ"], 1, target, post=post, out=lambda *_: None)
        self.assertEqual(db.holdings_dates(conn, "EWJ"), ["2024-05-31", "2024-08-31"])
        self.assertEqual(db.holdings(conn, "EWJ", as_of="2024-05-31")[0]["name"], "May 2024 amended")

    def test_dry_run_writes_nothing(self):
        path = write_folder(make_tables())
        target = os.path.join(tempfile.mkdtemp(), "t.db")
        stored = import_nport.run(path, ["EWJ"], 1, target, post=lambda jobs: [{} for _ in jobs], dry_run=True, out=lambda *_: None)
        self.assertEqual(stored, {})
        self.assertFalse(os.path.exists(target))


if __name__ == "__main__":
    unittest.main()
