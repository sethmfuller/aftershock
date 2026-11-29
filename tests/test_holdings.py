import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import holdings, metrics  # noqa: E402
from tests.test_backend import make_series  # noqa: E402

ISHARES = '''iShares MSCI Japan ETF
Fund Holdings as of,"Nov 26, 2026"
Inception Date,"Mar 12, 1996"
 
Ticker,Name,Sector,Asset Class,Market Value,Weight (%),Notional Value,Quantity,Price,Location,Exchange,Currency
"7203","TOYOTA MOTOR CORP","Consumer Discretionary","Equity","1","5.50","1","1","1","Japan","Tokyo Stock Exchange","JPY"
"6758","SONY GROUP CORP","Consumer Discretionary","Equity","1","4.00","1","1","1","Japan","Tokyo Stock Exchange","JPY"
"JPY","JPY CASH","Cash and/or Derivatives","Cash","1","0.10","1","1","1","Japan","-","JPY"
"XXXX","MYSTERY CO","Financials","Equity","1","0.50","1","1","1","Japan","Unknown Bourse","JPY"
'''


class HoldingsTest(unittest.TestCase):
    def test_parse_ishares(self):
        rows, as_of, skipped = holdings.parse_holdings_csv(ISHARES, "test")
        self.assertEqual(as_of, "Nov 26, 2026")
        self.assertEqual([r["yahoo_symbol"] for r in rows[:2]], ["7203.T", "6758.T"])
        self.assertEqual(len(rows), 3)  # cash dropped
        self.assertEqual(skipped, ["XXXX"])

    def test_plain_csv_and_hk_padding(self):
        rows, _, _ = holdings.parse_holdings_csv("ticker,name,weight,exchange\n700,TENCENT,8.1,Hong Kong Exchanges and Clearing Ltd\n", "t")
        self.assertEqual(rows[0]["yahoo_symbol"], "0700.HK")

    def test_bad_file(self):
        with self.assertRaises(ValueError):
            holdings.parse_holdings_csv("a,b\n1,2\n", "t")

    def test_contributors_rank_and_skip_missing(self):
        shock = make_series(shock_day="2023-06-01", shock=-0.10)
        calm = make_series()
        hs = [
            {"ticker": "A", "name": "A", "weight": 5.0, "yahoo_symbol": "A"},
            {"ticker": "B", "name": "B", "weight": 20.0, "yahoo_symbol": "B"},
            {"ticker": "C", "name": "C", "weight": 50.0, "yahoo_symbol": "NOPRICES"},
        ]
        out = holdings.contributors(hs, {"A": shock, "B": calm}, calm, "2023-06-01", 0)
        self.assertEqual([i["ticker"] for i in out], ["A", "B"])  # C has no prices: left out, not guessed
        self.assertAlmostEqual(out[0]["contribution"], 5.0 * out[0]["move"] / 100.0)
        self.assertLess(out[0]["move"], -9)

    def test_company_on_holiday_has_no_event_day_move(self):
        # The fund trades on the event day; the company's market is closed that day (a local holiday), so the
        # company's next close is days later. It must not be shown as an event-day move.
        etf = [("2025-04-01", 100.0), ("2025-04-02", 100.0), ("2025-04-03", 95.0), ("2025-04-04", 94.0),
               ("2025-04-07", 90.0), ("2025-04-08", 89.0)]
        closed = [("2025-04-01", 100.0), ("2025-04-02", 100.0), ("2025-04-07", 80.0), ("2025-04-08", 79.0)]
        hs = [{"ticker": "A", "name": "A", "weight": 10.0, "yahoo_symbol": "A"}]
        self.assertEqual(holdings.contributors(hs, {"A": closed}, etf, "2025-04-03", 0), [])
        # Window 1 ends 2025-04-04, also a closure for the company.
        self.assertEqual(holdings.contributors(hs, {"A": closed}, etf, "2025-04-03", 1), [])
        # Once it has a close on the fund's end date the move runs from its last close on or before the base date.
        out = holdings.contributors(hs, {"A": closed}, etf, "2025-04-07", 0)  # fund base 04-04, company base 04-02
        self.assertAlmostEqual(out[0]["move"], -20.0)

    def test_company_trading_on_a_day_the_fund_is_closed_uses_the_funds_dates(self):
        # US holiday on 2025-07-04: the fund's event-day window is 07-03 to 07-07, the company traded in between.
        etf = [("2025-07-02", 100.0), ("2025-07-03", 100.0), ("2025-07-07", 98.0)]
        co = [("2025-07-02", 50.0), ("2025-07-03", 50.0), ("2025-07-04", 45.0), ("2025-07-07", 40.0)]
        hs = [{"ticker": "A", "name": "A", "weight": 10.0, "yahoo_symbol": "A"}]
        out = holdings.contributors(hs, {"A": co}, etf, "2025-07-04", 0)
        self.assertAlmostEqual(out[0]["move"], -20.0)  # 07-03 close (50) to 07-07 close (40), same dates as the fund

    def test_stale_company_base_is_rejected(self):
        co = [("2025-01-01", 10.0), ("2025-02-10", 11.0)]
        self.assertIsNone(metrics.move_between(co, "2025-02-09", "2025-02-10"))  # base close is 39 days old
        self.assertAlmostEqual(metrics.move_between(co, "2025-01-05", "2025-02-10"), 10.0)

    def test_long_window_may_use_a_close_a_few_days_earlier(self):
        etf = [("2025-04-%02d" % d, 100.0) for d in range(1, 29) if date(2025, 4, d).weekday() < 5]
        co = [(d, 100.0 if d <= "2025-04-02" else 90.0) for d, _ in etf if d != "2025-04-10"]  # closed on 04-10
        hs = [{"ticker": "A", "name": "A", "weight": 10.0, "yahoo_symbol": "A"}]
        base, ends = metrics.window_dates(etf, "2025-04-03")
        self.assertEqual(ends[2], "2025-04-10")  # +1 week lands on the company's closed day
        self.assertAlmostEqual(holdings.contributors(hs, {"A": co}, etf, "2025-04-03", 2)[0]["move"], -10.0)
        self.assertIsNone(metrics.move_between(co, base, ends[2]))  # no slack: exact

    def test_window_dates_matches_window_moves(self):
        s = make_series()
        base, ends = metrics.window_dates(s, "2023-06-01")
        self.assertEqual(base, "2023-05-31")
        self.assertEqual(ends[0], "2023-06-01")
        self.assertAlmostEqual(metrics.move_between(s, base, ends[2]), metrics.window_moves(s, "2023-06-01")[2])
        self.assertEqual(metrics.window_dates(s, "2020-01-01"), (None, [None] * 4))


XLS = """<?xml version="1.0"?>
<ss:Workbook xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
<ss:Worksheet ss:Name="Disclaimers"><ss:Table><ss:Row><ss:Cell><ss:Data ss:Type="String">x</ss:Data></ss:Cell></ss:Row></ss:Table></ss:Worksheet>
<ss:Worksheet ss:Name="Holdings"><ss:Table>
<ss:Row><ss:Cell ss:HRef="https://x.test/?a=1&b=2"><ss:Data ss:Type="String">Fund Holdings as of</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Nov 25, 2026</ss:Data></ss:Cell></ss:Row>
<ss:Row><ss:Cell><ss:Data ss:Type="String">Ticker</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Name</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Asset Class</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Weight (%)</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Exchange</ss:Data></ss:Cell></ss:Row>
<ss:Row><ss:Cell><ss:Data ss:Type="String">7203</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">TOYOTA MOTOR</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Equity</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">4.2</ss:Data></ss:Cell><ss:Cell><ss:Data ss:Type="String">Tokyo Stock Exchange</ss:Data></ss:Cell></ss:Row>
</ss:Table></ss:Worksheet></ss:Workbook>"""


class SpreadsheetMLTest(unittest.TestCase):
    def test_parse_xls(self):
        rows, as_of, _ = holdings.parse_holdings_csv(XLS, "test")
        self.assertEqual(as_of, "Nov 25, 2026")
        self.assertEqual(rows[0]["yahoo_symbol"], "7203.T")
        self.assertEqual(rows[0]["weight"], 4.2)

    def test_market_weight_column(self):
        csv_text = "Ticker,Name,Asset Class,Market Weight,Exchange\nAAPL,APPLE,Equity,8.44,NASDAQ\n"
        rows, _, _ = holdings.parse_holdings_csv(csv_text, "test")
        self.assertEqual(rows[0]["weight"], 8.44)
        self.assertEqual(rows[0]["yahoo_symbol"], "AAPL")


class PickReportTest(unittest.TestCase):
    def test_latest_on_or_before_the_event(self):
        d = ["2025-05-31", "2024-05-31", "2024-08-05"]
        self.assertEqual(holdings.pick_report(d, "2024-08-05"), ("2024-08-05", 0))
        self.assertEqual(holdings.pick_report(d, "2024-08-06"), ("2024-08-05", 1))
        self.assertEqual(holdings.pick_report(d, "2025-04-03"), ("2024-08-05", 241))
        self.assertEqual(holdings.pick_report(d, "2030-01-01")[0], "2025-05-31")

    def test_event_before_every_report_uses_the_earliest_and_a_negative_gap(self):
        self.assertEqual(holdings.pick_report(["2024-05-31", "2025-05-31"], "2024-05-21"), ("2024-05-31", -10))

    def test_unknown_dates_and_no_reports(self):
        self.assertEqual(holdings.pick_report([""], "2024-01-01"), ("", None))
        self.assertEqual(holdings.pick_report(["", "2024-01-31"], "2024-03-01")[0], "2024-01-31")
        self.assertEqual(holdings.pick_report([], "2024-01-01"), (None, None))

    def test_gap_text(self):
        self.assertEqual([holdings.gap_text(d) for d in (1, 12, -59, 60, 200, 730, -1000)],
                         ["1 day", "12 days", "59 days", "2 months", "7 months", "2.0 years", "2.7 years"])


if __name__ == "__main__":
    unittest.main()
