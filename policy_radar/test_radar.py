"""离线合成样本测试。不写入用户的档案或预测。"""
from datetime import datetime, timedelta
from unittest import TestCase, main
from unittest.mock import patch
import json
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import analyze, INDEX, SECTORS, check_review
from forecast import signal, price_context, settle, record, report
from radar import CST, dashboard, snapshot
from sources import collect, extract, listing, parse_quote, parse_date, quotes

NOW = datetime(2026, 12, 16, 18, 30, tzinfo=CST)
DAY = NOW.date()
CODE = SECTORS["家电"]
PRICE = dict(error="",move=.2,market=.1,code=CODE,close=1.2)


def policy(body="加大家电以旧换新补贴。", title="关于补贴调整的通知", age=0, key="one"):
    return dict(id=key, body=body, date=(DAY-timedelta(days=age)).isoformat(),
                title=title, source="测试", url="https://www.gov.cn/example", first=NOW.isoformat(), error="")


def doc(*args,**kwargs):
    return analyze(policy(*args,**kwargs),DAY,{})


def call(*docs, sector="家电", **kw):
    return signal(sector,docs,{**PRICE,**kw})


def example_market(n=21):
    days = [(DAY+timedelta(days=i-20)).isoformat() for i in range(n)]
    return {k:dict(prices={d:1.2+i*.01 for i,d in enumerate(days)},error="") for k in [INDEX,CODE]}


class TestAcquisition(TestCase):
    def test_date(self):
        self.assertEqual(parse_date("12-30",DAY.replace(month=1,day=3)).year,2025)
        self.assertEqual(parse_date("2026/12/16", DAY),DAY)

    def test_listing(self):
        raw = '<ul><li><a href="./p.htm">具体政策文件通知</a><span>2026-12-16</span></li><li><a href="https://bad.example/">不明来源外部项目</a><span>2026-12-16</span></li></ul>'
        data = listing("发改委通知",DAY,raw)
        self.assertEqual(len(data),1)
        self.assertTrue(data[0]["url"].endswith("/tz/p.htm"))
        with self.assertRaises(ValueError):
            listing("发改委通知",DAY,"<div>页面不存在</div>")

    def test_skips_scripts(self):
        self.assertEqual(extract('<div id="zoom"><script>污染</script><p>'+'正文'*40+'</p></div>'),"正文"*40)
        with self.assertRaises(ValueError):
            extract("<p>只有标题</p>")

    def test_dedup_reissue_and_cache(self):
        archive={}
        listing_data=[dict(TITLE="关于购车补贴的通知",URL=f"https://www.gov.cn/{i}.htm",DOCRELPUBTIME=d)
                      for i,d in enumerate(["2026-12-02","2026-12-03","2026-12-16"])]
        def fetch(url):
            if url.endswith(".json"):
                return json.dumps(listing_data)
            return '<div id="zoom">'+"补贴细则。"*18+"</div>"
        with patch("sources.FEEDS",{"国务院":"https://www.gov.cn/test.json"}):
            for _ in range(2):
                self.assertFalse(collect(archive,NOW,fetch=fetch)[0]["error"])
            self.assertEqual(len(archive),2)
            def offline(url):
                raise OSError("断网")
            self.assertTrue(collect(archive,NOW,fetch=offline)[0]["error"])
            self.assertEqual(len(archive),2)

    def test_hour_and_fallback(self):
        p=example_market()[CODE]["prices"]
        raw=json.dumps([dict(day=d,open=c,close=c) for d,c in p.items()])
        with self.assertRaises(ValueError):
            parse_quote(raw,CODE,NOW.replace(hour=14),"新浪财经")
        self.assertEqual(parse_quote(raw,CODE,NOW,"新浪财经")["prices"],p)
        def fetch(url):
            if "sina" in url:
                raise OSError("临时故障")
            return json.dumps({"data":{"code":CODE[2:],"name":"家电","klines":[f"{d},0,{c}" for d,c in p.items()]}})
        cache={}
        with patch("sources.time.sleep"):
            quotes(cache,[CODE],NOW,fetch=fetch)
            self.assertEqual(cache[CODE]["vendor"],"东方财富")
            quotes(cache,[CODE],NOW,fetch=lambda url:"{}")
            self.assertTrue(cache[CODE]["error"])
            self.assertEqual(cache[CODE]["prices"],p)

    def test_stale_and_missing(self):
        q=example_market()
        self.assertFalse(price_context(q,CODE,str(DAY))["error"])
        self.assertTrue(price_context(q,CODE,str(DAY+timedelta(days=1)))["error"])
        q[CODE]["prices"].pop((DAY-timedelta(days=2)).isoformat())
        self.assertTrue(price_context(q,CODE,str(DAY))["error"])


class TestReasoning(TestCase):
    def test_positive_negative_and_opposed(self):
        self.assertEqual(call(doc())["direction"],1)
        bad=doc("取消家电以旧换新补贴。",key="bad")
        self.assertEqual(call(bad)["direction"],-1)
        self.assertEqual(call(doc(),bad)["direction"],0)
        self.assertEqual(call(doc("加大家电补贴。取消家电补贴。"))["direction"],0)
        self.assertEqual(call(doc("加大家电补贴。加大家电补贴。"))["score"],2)

    def test_ignore_false_signals(self):
        for s in ["并未取消家电补贴。","关于取消家电补贴的传闻不实。","暂不提高家电补贴。","已废止的《取消家电补贴的办法》。","根据《取消家电补贴的办法》。", "有关事项另行通知。"]:
            self.assertFalse(doc(s)["hits"],s)
        self.assertEqual(call(doc("","提高家电补贴的通知"))["direction"],0)

    def test_scope_and_stage(self):
        for title in ["补贴办法（征求意见稿）","政策解读","与会讲话","会议精神","试验文本"]:
            self.assertEqual(call(doc(title=title))["score"],0)
        d=doc("将新能源汽车的增值税出口退税率由13%下调至9%。")
        self.assertEqual([h["sector"] for h in d["hits"]],["新能源车"])
        self.assertEqual(call(d,sector="新能源车")["direction"],-1)
        self.assertEqual(call(doc("小汽车、摩托车、游艇消费税在零售环节征收。"),sector="汽车")["direction"],0)

    def test_weights(self):
        self.assertEqual(call(doc(age=5))["score"],1)
        self.assertEqual(call(doc(age=14))["score"],0)
        self.assertEqual(call(doc(age=-1))["score"],0)
        self.assertEqual(call(doc("自2027年5月1日起，提高家电补贴。"))["score"],1)
        self.assertEqual(call(doc("加快流域防洪数智化建设。"),doc("加强事故隐患排查治理信息化建设。",key="b"),sector="软件")["direction"],0)

    def test_review(self):
        p=policy("甲乙丙丁戊己庚辛壬癸。")
        e=dict(sector="家电",points=1,direct=True,quote="甲乙丙丁戊己庚辛",label="例",why="原因",risk="条件",chain=["甲","乙","丙"])
        self.assertEqual(analyze(p,DAY,{"one":[e]})["hits"][0]["score"],1)
        for entries in [[e,e],[dict(e,quote="不存在的这段政策原文")],[dict(e,points=3)],[dict(e,sector="未知")]]:
            with self.assertRaises(ValueError):
                check_review(p,entries)

    def test_veto(self):
        for fields in [dict(move=5),dict(move=-4),dict(market=-3.2),dict(error="缺少行情")]:
            self.assertEqual(call(doc(),**fields)["direction"],0)
        q=example_market()
        with patch.dict(SECTORS,{"家电":CODE},clear=True):
            for feeds in [[],[dict(error="断网",checked=NOW.isoformat())],[dict(error="",checked="2026-12-15")]]:
                self.assertEqual(report([doc()],q,feeds,NOW)[0][0]["direction"],0)

    def test_safe_embedding(self):
        injection="</script><script>alert(1)</script>"
        self.assertNotIn(injection,dashboard(dict(text=injection)))


class TestOutcomes(TestCase):
    def test_factor_snapshot(self):
        payload=dict(now=NOW.isoformat(),version="test",rows=[call(doc())],warning="断网")
        with TemporaryDirectory() as output:
            root=Path(output)
            path=root/"policy_factors.csv"
            snapshot(root,payload)
            payload["warning"]=""
            snapshot(root,payload)
            payload["rows"][0]["score"]=-1
            snapshot(root,payload)
            with path.open(encoding="utf-8-sig",newline="") as f:
                data=list(csv.DictReader(f))
            self.assertEqual(len(data),1)
            self.assertEqual(float(data[0]["x_policy"]),2)

    def test_first_judgment_preserved(self):
        history=[]
        q=example_market()
        record(history,[call(doc())],[doc()],q,NOW)
        record(history,[call(doc("取消家电补贴。"))],[doc("取消家电补贴。")],q,NOW)
        self.assertEqual(len(history),1)
        self.assertEqual(history[0]["direction"],1)
        self.assertEqual(history[0]["references"][0]["hit"]["points"],2)
        self.assertNotIn("end",history[0])

    def test_due_and_no_lookahead(self):
        history=[dict(day=DAY.isoformat(),direction=1,code=CODE,base=1.4)]
        settle(history,example_market(25))
        self.assertNotIn("end",history[0])
        q=example_market(26)
        q[CODE]["prices"].pop((DAY+timedelta(days=2)).isoformat())
        settle(history,q)
        self.assertNotIn("end",history[0])
        settle(history,example_market(27))
        self.assertTrue(history[0]["hit"])
        self.assertEqual(history[0]["end"],(DAY+timedelta(days=5)).isoformat())
        q=example_market(27)
        q[CODE]["prices"][history[0]["end"]]=.5
        settle(history,q)
        self.assertTrue(history[0]["hit"])

    def test_flat_is_not_a_hit(self):
        q=example_market(26)
        t=sorted(q[CODE]["prices"])[-1]
        row=dict(day=DAY.isoformat(),direction=-1,code=CODE,base=q[CODE]["prices"][t])
        settle([row],q)
        self.assertFalse(row["hit"])


if __name__=="__main__":
    main()
