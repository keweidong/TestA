"""Run without network access using python -B -m unittest -v."""
import contextlib
import csv
from datetime import date, datetime, timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import daily
from factors import compile_stock, ensure_series, pct
from sources import CN, Feeds, number, safe_link, table
from valuation import ddm, dividends, implied_growth, pb_value, relative, rolling


def quotes():
    return [dict(TRADE_DATE=str(date(2026, 12, 16)-timedelta(days=i)),
                 SECURITY_CODE="600036", SECURITY_NAME_ABBR="测试银行", BOARD_NAME="银行",
                 PB_MRQ=1, PE_TTM=9, TOTAL_SHARES=100, CLOSE_PRICE=42, CHANGE_RATE=0)
            for i in range(150)]


def data():
    test = Feeds()
    test.values = {"行情估值": quotes(), "日线核对": {"2026-12-16": [42, 200]},
                   "财报": [dict(ORG_TYPE="银行", REPORT_DATE=period, NOTICE_DATE=notice,
                               EPSJB=eps, BPS=book, PARENTNETPROFIT=eps * 100)
                          for period, notice, eps, book in [
                              ("2026-12-31", "2027-03-26", 100, 200),
                              ("2026-09-30", "2026-10-31", 4.5, 42),
                              ("2025-12-31", "2026-03-31", 5, 40),
                              ("2025-09-30", "2025-10-30", 4, 38)]]}
    return test


def sample(stock=None, previous=None):
    config = daily.read_json(daily.ROOT / "settings.json")
    return compile_stock("600036", stock or data(), Feeds(), "测试行业",
                         datetime(2026, 12, 16, 18, 30, tzinfo=CN), config, previous)


class Pricing(unittest.TestCase):
    def test_pb_identity(self):
        self.assertAlmostEqual(pb_value(42, 11, 11, 3), 42)
        self.assertLess(pb_value(42, 10, 11, 3), 42)

    def test_constant_dividends(self):
        value, terminal = ddm(5, 0, 100, 10, 0, 10)
        self.assertAlmostEqual(value, 50)
        self.assertAlmostEqual(terminal, 50/1.1**5)

    def test_implied_roundtrip(self):
        expected, _ = ddm(10, 7, 70, 9, 3, 15)
        self.assertAlmostEqual(implied_growth(expected, 10, 70, 9, 3, 15), 7)

    def test_model_limits(self):
        with self.assertRaises(ValueError):
            ddm(2, 3, 80, 5, 5, 10)
        with self.assertRaises(ValueError):
            pb_value(10, 2, 10, 3)
        with self.assertRaises(ValueError):
            ddm(-1, 0, 90, 8, 2, 15)

    def test_date_and_rolling(self):
        s = sample()
        self.assertEqual(s["info"]["eps"], 5.5)
        self.assertEqual(s["info"]["period"], "2026-09-30")
        self.assertEqual(s["info"]["roe"], 13.75)
        self.assertEqual(rolling({"2025-12-31": {"E": 7}}, "E"), 7)
        self.assertIsNone(rolling({"2026-09-30": {"E": 5}}, "E"))

    def test_negative_profit(self):
        f = data()
        f.values["财报"][1]["EPSJB"] = -10
        self.assertIsNone(sample(f)["model"])

    def test_nonbank_and_dividend_absence(self):
        f = data()
        for r in f.values["财报"]:
            r["ORG_TYPE"] = "通用"
        for q in f.values["行情估值"]:
            q["BOARD_NAME"] = "家电"
        s = sample(f)
        self.assertIsNone(s["model"])
        self.assertAlmostEqual(s["relative"]["levels"][1], 9 * 5.5)
        f.values["分红"] = [dict(ASSIGN_PROGRESS="实施分配", PRETAX_BONUS_RMB=20,
                              REPORT_DATE="2025-12-31", EX_DIVIDEND_DATE="2026-05-01", NOTICE_DATE="2026-04-18")]
        self.assertAlmostEqual(sample(f)["model"]["cases"][1]["pay"], 40)

    def test_dividend_dates_and_units(self):
        def record(ex, amount, fy, notice="2026-03-01"):
            return dict(ASSIGN_PROGRESS="实施分配", PRETAX_BONUS_RMB=amount,
                        REPORT_DATE=fy, EX_DIVIDEND_DATE=ex, NOTICE_DATE=notice)
        records = [record("2026-02-01", 10, "2025-06-30", "2026-01-01"),
                   record("2026-05-01", 20, "2025-12-31"),
                   record("2026-12-18", 256, "2026-09-30"),
                   record("2026-12-30", 18, "2026-09-30", "2026-12-22")]
        d = dividends(records, "2026-12-16", "2026-12-16", {"2025-12-31": {"EPSJB": 5}})
        self.assertEqual(d["annual_payout"], 60)
        self.assertEqual(d["cash_paid"], 3)
        self.assertEqual([e["amount"] for e in d["upcoming"]], [25.6])

    def test_multiples(self):
        qs = quotes()
        for n, q in enumerate(qs):
            q["PB_MRQ"] = n+1
        qs[-1]["PB_MRQ"] = -1
        h = relative(qs, True, 4, 10)
        self.assertEqual(h["n"], 149)
        self.assertEqual(h["levels"][1], 750)
        self.assertIsNone(relative(qs[:10], True, 4, 10))

    def test_intraday_and_duplicates(self):
        qs = quotes()
        self.assertEqual(ensure_series(qs, "2026-12-15")[0]["TRADE_DATE"], "2026-12-15")
        with self.assertRaises(ValueError):
            ensure_series(qs + qs, "2026-12-16")
        self.assertAlmostEqual(pct([10, -10], 2), -1)
        self.assertIsNone(pct([None, 2], 2))

    def test_disagreement_stops(self):
        f = data()
        f.values["日线核对"]["2026-12-16"][0] += 2
        with self.assertRaisesRegex(ValueError, "不一致"):
            sample(f)

    def test_no_financials(self):
        f = data()
        del f.values["财报"]
        with self.assertRaisesRegex(ValueError, "财报"):
            sample(f)

    def test_no_fabricated_news_or_margin(self):
        s = sample()
        self.assertEqual(s["events"]["公司公告"], [])
        self.assertFalse(any(row[0] in ("事件样本", "资金与持股") for row in s["factors"]))

    def test_prior_forecast_same_year(self):
        f = data()
        f.values["盈利预期"] = [{"YEAR2": 2027, "YEAR_MARK2": "E", "EPS2": 6}]
        before = sample()
        before["forecast"] = {"2026": 4, "2027": 5}
        self.assertAlmostEqual(next(r[2] for r in sample(f, before)["factors"] if "较上次采集" in r[1]), 20)


class Tooling(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(daily.codes_from("000001，600036 # 例子\n000001"), ["000001", "600036"])
        with self.assertRaises(ValueError):
            daily.codes_from("600036..")
        self.assertIsNone(number("NaN"))

    def test_wrong_feed_rejected(self):
        _, parse = table("RPT_TEST", "END_DATE", "600036")
        with self.assertRaises(ValueError):
            parse(json.dumps({"result": {"data": [{"SECURITY_CODE": "000001"}]}}))

    def test_escaping(self):
        with self.assertRaises(ValueError):
            safe_link("https://sina.com.cn.example.org/", "sina.com.cn")
        html = daily.render([{"name": "</script><script>console.log(1)"}], {})
        self.assertNotIn("</script><script>console", html)
        self.assertEqual(daily.csv_safe("=1+1"), "'=1+1")

    def test_snapshot_dedup_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            p = root / "history" / "600036"
            for d in ("2026-12-15_12", "2026-12-16_13", "2026-12-16_17"):
                s = sample()
                s["asof"] = d.replace("_", " ") + ":00:00"
                daily.atomic(p / (d+".json"), daily.encode(s))
            daily.export(root, "600036")
            with (p/"factors.csv").open(encoding="utf-8-sig") as f:
                times = {row[0] for row in list(csv.reader(f))[1:]}
            self.assertEqual(times, {"2026-12-15 12:00:00", "2026-12-16 17:00:00"})
            self.assertEqual(daily.latest(root, "600036", "2026-12-16")["asof"], "2026-12-15 12:00:00")
            with patch.object(Feeds, "fetch", side_effect=AssertionError("联网")):
                path, result = daily.collect(["600036"], {}, root, True)
                self.assertEqual(result, 0)
                self.assertIn("测试银行", path.read_text(encoding="utf-8"))

    def test_error_keeps_last_report(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            (root/"report.html").write_text("previous")
            def down(self, _):
                self.errors["行情估值"] = "断网"
                return self
            with patch.object(Feeds, "fetch", down):
                self.assertEqual(daily.collect(["600036"], {}, root), (None, 1))
            self.assertEqual((root/"report.html").read_text(), "previous")


if __name__ == "__main__":
    unittest.main()
