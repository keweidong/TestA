"""Public read-only data feeds. No accounts, tokens, plug-ins or paid SDKs."""
from __future__ import annotations

import concurrent.futures as cf
from datetime import date, datetime, timedelta, timezone
import gzip
import html
import json
import math
import re
import time
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import Request, urlopen

CN = timezone(timedelta(hours=8))
BASE = "https://datacenter-web.eastmoney.com/api/data/v1/get?"
GOV = "https://www.gov.cn/zhengce/index.htm"
QUOTE = "https://push2his.eastmoney.com/api/qt/stock/"
COLUMNS = ("SECURITY_CODE,SECURITY_NAME_ABBR,TRADE_DATE,CLOSE_PRICE,CHANGE_RATE,"
           "TOTAL_SHARES,FREE_SHARES_A,PE_TTM,PB_MRQ,BOARD_NAME,ORIG_BOARD_CODE")


def number(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def day(x):
    try:
        return date.fromisoformat(str(x)[:10]).isoformat()
    except ValueError:
        return ""


def clean(x):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", x)).split())[:200]


def safe_link(url, host):
    url = url.replace("http://", "https://", 1)
    domain = urlparse(url)
    if domain.scheme != "https" or not (domain.hostname == host or (domain.hostname or "").endswith("." + host)):
        raise ValueError("链接域名不符")
    return url


def symbol(code):
    if not re.fullmatch(r"(?:60[0135]|68[89]|00[0123]|30[01])\d{3}", code):
        raise ValueError(f"仅支持沪深 A 股六位代码，收到 {code!r}")
    return ("sh" if code.startswith("6") else "sz") + code


def read(url):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
               "Accept-Encoding": "gzip", "Accept": "*/*"}
    if "eastmoney.com/" in url:
        headers["Referer"] = "https://quote.eastmoney.com/"
    with urlopen(Request(url, headers=headers), timeout=9) as response:
        raw = response.read(6_000_000)
        if response.info().get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("gb18030", "replace")


def table(name, sort, code=None, size=6, columns="ALL", field="SECURITY_CODE"):
    params = dict(reportName=name, columns=columns, pageSize=size, pageNumber=1, source="WEB", client="WEB")
    if sort:
        params.update(sortColumns=sort, sortTypes=-1)
    if code:
        params["filter"] = f'({field}="{code}")'
    url = BASE + urlencode(params, safe=",")
    def parse(s):
        obj = json.loads(s)
        if obj.get("code") == 9201:
            return []
        rows = (obj.get("result") or {}).get("data")
        if not rows:
            raise ValueError(obj.get("message") or "未返回数据")
        if code and any(row.get(field) != code for row in rows):
            raise ValueError("返回了其他股票的数据")
        if sort:
            rows.sort(key=lambda r: r.get(sort) or "", reverse=True)
        return rows
    return url, parse


def sina_series(sym):
    url = ("https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?"
           + urlencode(dict(symbol=sym, scale=240, ma="no", datalen=120)))
    def parse(s):
        bars = {day(r["day"]): [number(r["close"]), number(r.get("volume"))] for r in json.loads(s)}
        return {d: pair for d, pair in bars.items() if d and (pair[0] or 0) > 0}
    return url, parse


def sector_series(board):
    url = (QUOTE + "kline/get?secid=90." + board + "&klt=101&fqt=0&lmt=90&end=20500101"
           "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61")
    def parse(s):
        obj = json.loads(s)["data"]
        if obj["code"] != board:
            raise ValueError("板块不一致")
        bars = [k.split(",") for k in obj["klines"]]
        return {r[0]: [float(r[2]), None] for r in bars}
    return url, parse


def breadth(s):
    d = re.search(r'(\d{4}-\d{2}-\d{2})，A股', s)[1]
    counts = {k: int(v) for k, v in re.findall(r"<td>(上涨|下跌|平盘|涨停|跌停)</td>\s*<td[^>]*>(\d+)</td>", s)}
    if len(counts) != 5:
        raise ValueError("市场统计列不全")
    return {"date": d, **counts}


def overseas(s):
    result = {}
    for name, txt in re.findall(r'v_([\w.]+)="([^"]+)"', s):
        fields = txt.split("~")
        if len(fields) > 32:
            d = day(fields[30].replace("/", "-"))
            if d:
                result[name] = [d, number(fields[32])]
    return result


def policies(s):
    items = []
    seen = set()
    pattern = r'<a href="([^"]*content_\d+\.htm)"[^>]*>\s*([^<]+?)\s*</a>\s*<span>\s*(\d{4}-\d{2}-\d{2})'
    for link, title, d in re.findall(pattern, s):
        if title in seen:
            continue
        seen.add(title)
        items.append([d, clean(title), safe_link(urljoin(GOV, link), "gov.cn")])
    return sorted(items, reverse=True)[:12]


def headlines(s):
    pattern = r"""(\d{4}-\d\d-\d\d)\s+(\d\d:\d\d)\s+<a [^>]*?href=['"]([^'"]+)['"][^>]*>(.*?)</a>"""
    items, seen = [], set()
    for d, t, url, title in re.findall(pattern, html.unescape(s), re.S | re.I):
        title = clean(title)
        if not title or title in seen:
            continue
        try:
            link = safe_link(url, "sina.com.cn")
        except ValueError:
            continue
        items.append([d + " " + t, title, link])
        seen.add(title)
    return sorted(items, reverse=True)


def notices(s, code):
    data = json.loads(s)["data"]["list"]
    result = []
    for row in data:
        key = row["art_code"]
        if not re.fullmatch("AN[0-9]+", key) or not any(v["stock_code"] == code for v in row["codes"]):
            continue
        d = row.get("display_time") or row["notice_date"]
        result.append([d[:16], clean(row["title"]), f"https://data.eastmoney.com/notices/detail/{code}/{key}.html"])
    return sorted(result, reverse=True)


def shared_feeds():
    return {
        "沪深300": sina_series("sh000300"),
        "市场广度": ("https://www.legulegu.com/stockdata/market-activity", breadth),
        "海外行情": ("https://qt.gtimg.cn/q=hkHSI,us.INX,us.IXIC", overseas),
        "制造业PMI": table("RPT_ECONOMY_PMI", "REPORT_DATE"),
        "CPI": table("RPT_ECONOMY_CPI", "REPORT_DATE"),
        "货币供应": table("RPT_ECONOMY_CURRENCY_SUPPLY", "REPORT_DATE"),
        "国债收益率": table("RPTA_WEB_TREASURYYIELD", "SOLAR_DATE", size=12),
        "LPR": table("RPTA_WEB_RATE", "TRADE_DATE"),
        "政策": (GOV, policies),
    }


def stock_feeds(code):
    sym = symbol(code)
    secid = ("1." if code.startswith("6") else "0.") + code
    def financial(s):
        rows = json.loads(s)["data"]
        if any(r["SECURITY_CODE"] != code or r.get("CURRENCY") != "CNY" for r in rows):
            raise ValueError("财务币种或证券代码不符")
        return rows

    def flow(s):
        data = json.loads(s)["data"]
        if data["code"] != code:
            raise ValueError("资金流代码不符")
        return [(day(row[0]), float(row[1]), float(row[6])) for row in
                (line.split(",") for line in data["klines"])]

    return {
        "行情估值": table("RPT_VALUEANALYSIS_DET", "TRADE_DATE", code, 1300, COLUMNS),
        "财报": (f"https://emweb.securities.eastmoney.com/PC_HSF10/NewFinanceAnalysis/ZYZBAjaxNew?code={sym.upper()}&type=0", financial),
        "日线核对": sina_series(sym),
        "股东户数": table("RPT_HOLDERNUM_DET", "END_DATE", code),
        "融资融券": table("RPTA_WEB_RZRQ_GGMX", "DATE", code, 10, field="SCODE"),
        "分红": table("RPT_SHAREBONUS_DET", "EX_DIVIDEND_DATE", code, 20),
        "盈利预期": table("RPT_WEB_RESPREDICT", "", code),
        "资金流": (QUOTE + f"fflow/daykline/get?lmt=5&klt=101&secid={secid}"
                "&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63", flow),
        "公司公告": (f"https://np-anotice-stock.eastmoney.com/api/security/ann?sr=-1&page_size=40&page_index=1&ann_type=A&stock_list={code}",
                 lambda s: notices(s, code)),
        "相关资讯": (f"https://vip.stock.finance.sina.com.cn/corp/view/vCB_AllNewsStock.php?symbol={sym}&Page=1", headlines),
    }


class Feeds:
    """Keep successes and failures separate. A failed optional feed never becomes zero."""
    def __init__(self):
        self.values, self.links, self.errors = {}, {}, {}

    @staticmethod
    def load(feed):
        url, parse = feed
        for attempt in range(2):
            try:
                result = parse(read(url))
                if not result:
                    raise ValueError("无记录或格式已变化")
                return result
            except Exception:
                if attempt:
                    raise
                time.sleep(0.7)

    def fetch(self, feeds):
        with cf.ThreadPoolExecutor(max_workers=4) as pool:
            tasks = {pool.submit(self.load, feed): name for name, feed in feeds.items()}
            for task in cf.as_completed(tasks):
                name = tasks[task]
                self.links[name] = feeds[name][0]
                try:
                    self.values[name] = task.result()
                except Exception as ex:
                    self.errors[name] = str(ex)[:125] or type(ex).__name__
        return self

    def industry(self, benchmarks):
        cur = self.values.get("行情估值", [{}])[0]
        sector = cur.get("BOARD_NAME", "").rstrip("ⅠⅡⅢ")
        if sector in benchmarks:
            key, title = benchmarks[sector]
            if not re.fullmatch(r"(sh|sz)\d{6}", key):
                raise ValueError("行业指数代码有误")
            self.fetch({"行业": sina_series(key)})
            return title + " " + key
        orig = str(cur.get("ORIG_BOARD_CODE") or "")
        if orig.isdigit():
            key = "BK" + orig.zfill(4)
            self.fetch({"行业": sector_series(key)})
            return sector + " " + key
        return "未匹配"
