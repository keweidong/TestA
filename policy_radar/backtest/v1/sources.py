"""公开栏目和日线。只访问白名单 HTTPS 地址，curl 使用系统的证书信任库。"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit, urlunsplit
import hashlib
import json
import math
import os
import re
import subprocess
import time

from lxml import html

# 顺序也决定同一链接出现多次时的首选标题。
FEEDS = {
    "国务院": "https://www.gov.cn/zhengce/zuixin/ZUIXINZHENGCE.json",
    "财政部税政司": "https://szs.mof.gov.cn/zhengcefabu/",
    "财政部": "https://www.mof.gov.cn/zhengwuxinxi/zhengcefabu/",
    "发改委通知": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/",
    "发改委规范性文件": "https://www.ndrc.gov.cn/xxgk/zcfb/ghxwj/",
    "人民银行": "https://www.pbc.gov.cn/goutongjiaoliu/113456/113469/index.html",
    "证监会": "https://www.csrc.gov.cn/",
    "国家能源局": "https://www.nea.gov.cn/",
    "商务部": "https://www.mofcom.gov.cn/",
    "国家医保局": "https://www.nhsa.gov.cn/",
}
EAST = ("https://push2his.eastmoney.com/api/qt/stock/kline/get?secid={}"
        "&fields1=f1,f2,f3,f4,f5,f6&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61"
        "&klt=101&fqt=0&end=20500101&lmt=100")
SINA = ("https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
        "?symbol={}&scale=240&ma=no&datalen=100")
DOMAINS = {urlsplit(u).hostname for u in FEEDS.values()} | {"push2his.eastmoney.com", "quotes.sina.cn"}


def quote_url(code, vendor):
    secid = ("1." if code.startswith("sh") else "0.") + code[2:]
    return EAST.format(secid) if vendor == "东方财富" else SINA.format(code)
CURL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe") if os.name == "nt" else "curl"


def download(url):
    host = urlsplit(url).hostname or ""
    if urlsplit(url).scheme != "https" or not (host in DOMAINS or host.endswith(".mof.gov.cn")):
        raise ValueError("链接不在来源范围内")
    for attempt in range(2):
        p = subprocess.run([CURL, "-q", "-fsS", "--proto", "=https", "--max-time", "16",
                            "--max-filesize", "5000000", "--compressed", "--", url],
                           capture_output=True, timeout=21,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if not p.returncode:
            s = p.stdout.decode("utf-8-sig", "replace")
            return p.stdout.decode("gb18030", "replace") if s.count("\ufffd") > 10 else s
        if attempt or p.returncode == 22:
            raise OSError(p.stderr.decode("utf-8", "replace").strip()[:105])
        time.sleep(0.7)


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def compact(text):
    return re.sub(r"[\s\u200b\ufeff]+", "", text)


def canonical(base, href):
    p = urlsplit(urljoin(base, href.strip()))
    if p.scheme not in ("http", "https") or not p.hostname or p.netloc != p.hostname:
        raise ValueError("非网页链接")
    return urlunsplit(("https", p.hostname, p.path, p.query, ""))


def parse_date(s, today):
    m = re.search(r"(?:(20\d{2})[-/])?(\d{1,2})[-/](\d{1,2})", s)
    if not m:
        raise ValueError("无日期")
    y, m, d = m.groups()
    when = date(int(y or today.year), int(m), int(d))
    if not y and when > today + timedelta(days=14):
        when = when.replace(year=when.year - 1)
    return when


def items(feed, raw, today):
    if feed == "国务院":
        for item in json.loads(raw):
            yield clean(item["TITLE"]), item["URL"], item["DOCRELPUBTIME"]
        return
    root = html.fromstring(raw)
    if feed == "人民银行":
        links = root.xpath('//td[span]/font/a[@istitle and @href]')
    else:
        links = root.xpath('//li[span or p/i]/a[@href]')
    for a in links:
        title = clean(a.get("title") or a.text_content())
        href = a.get("href")
        if len(title) < 5:
            continue
        if feed == "人民银行":
            if not re.search("发布|印发|政策|利率|利息|公告|通知|意见|降准|准备金|贷款|再贴现|再贷款|决定|调整|改革|会议精神|方案|办法", title):
                continue
            if re.search("国际货币基金|统计数据|指标分析|发布《中国金融稳定报告", title):
                continue
        elif feed == "证监会" and ("/csrc/c100028/c" not in href or
                not re.search("政策|办法|印发|发布|修改|意见|改革|制度|会议精神|公告|措施|规定|规则|试点|通知|指引", title)):
            continue
        elif feed == "国家能源局" and (not (re.search("关于|公告|印发", title) and
                re.search("通知|公告|意见|办法|方案|规定|指引|规则", title))
                or "工资总额" in title or "解读" in title):
            continue
        elif feed == "商务部" and "/zwgk/zcfb/art/" not in href:
            continue
        elif feed == "国家医保局" and "art_104_" not in href:
            continue
        stamp = a.xpath('ancestor::*[self::li or self::td][1]/span | ancestor::li[1]/p/i')
        if stamp:
            yield title, href, clean(stamp[-1].text_content())


def listing(feed, today, raw):
    found = {}
    for title, href, stamp in items(feed, raw, today):
        try:
            link = canonical(FEEDS[feed], href)
            when = parse_date(stamp, today)
        except ValueError:
            continue
        host = urlsplit(link).hostname
        if host not in DOMAINS and not host.endswith(".mof.gov.cn"):
            continue
        if when <= today:
            found.setdefault(link, dict(title=title, source=feed, url=link, date=when.isoformat()))
    if not found:
        raise ValueError("未读到有效的列表日期和链接，请核对栏目")
    return sorted(found.values(), key=lambda x: x["date"], reverse=True)


def extract(raw):
    t = html.fromstring(raw)
    for bad in t.xpath("//script|//style|//noscript|//iframe|//form"):
        bad.drop_tree()
    areas = t.xpath('//*[@id="UCAP-CONTENT" or @id="zoom" or @id="detailContent" or '
                    '@class="detail-news" or @class="my_doccontent" or @class="TRS_Editor" or @class="article_con" '
                    'or contains(@class,"art-con-bottonmLine") or @class="TRS_UEDITOR"]')
    if not areas:
        raise ValueError("未识别正文区域")
    area = max(areas, key=lambda n: len(n.text_content()))
    for node in area.xpath('.//br|.//p|.//div|.//tr'):
        node.tail = "\n" + (node.tail or "")
    body = "\n".join(x for line in area.text_content().splitlines() if (x := compact(line)))
    if len(body) < 50:
        raise ValueError("正文过短或只有附件")
    return body[:65000]


def identity(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def slug(title):
    # 同一印发通知有时带文号，有时省略。保留年份、版本、正式稿/征求意见稿的差别。
    t = re.sub(r"[(（][^()（）]*〔\d{4}〕\d+号[）)]$", "", compact(title))
    return re.sub(r"[《》“”〈〉，。、（）()]", "", t)


def collect(policies, now, days=90, fetch=download):
    today = now.date()
    status, rows = [], {}

    def get_list(feed):
        try:
            return listing(feed, today, fetch(FEEDS[feed])), ""
        except Exception as e:
            return [], str(e)[:125]

    with ThreadPoolExecutor(5) as pool:
        for feed, (batch, error) in zip(FEEDS, pool.map(get_list, FEEDS)):
            recent = [b for b in batch if (today - date.fromisoformat(b["date"])).days < days]
            for b in recent:
                rows.setdefault(b["url"], b)
            status.append(dict(name=feed, url=FEEDS[feed], count=len(recent),
                               latest=batch[0]["date"] if batch else "", error=error))
    # 跨栏目一周内的同标题通常是转载。隔月、隔年同名文件不能永久合并。
    seen = {}
    for k, doc in policies.items():
        seen.setdefault(slug(doc["title"]), []).append(k)
    todo = []
    for url, r in sorted(rows.items(), key=lambda kv: kv[1]["date"]):
        k = identity(url)
        matches = seen.setdefault(slug(r["title"]), [])
        published = date.fromisoformat(r["date"])
        key = k if k in policies else next((old for old in matches if
               abs((published-date.fromisoformat(policies[old]["date"])).days) <= 7), k)
        if key not in policies:
            policies[key] = dict(**r, id=key, first=now.isoformat(timespec="seconds"), body="", error="")
            matches.append(key)
        doc = policies[key]
        if not doc["body"] and key not in todo and (
                doc.get("last_try","")[:10] != today.isoformat() or (today-published).days < 14):
            todo.append(key)

    def detail(key):
        try:
            return extract(fetch(policies[key]["url"])), ""
        except Exception as e:
            return "", str(e)[:125]

    with ThreadPoolExecutor(4) as pool:
        for key, (body, error) in zip(todo, pool.map(detail, todo)):
            policies[key].update(body=body, error=error, last_try=now.isoformat(timespec="seconds"))
            if body:
                policies[key]["read"] = now.isoformat(timespec="seconds")
    return status


def parse_quote(raw, code, now, vendor):
    data = json.loads(raw)
    if vendor == "东方财富":
        data = data["data"]
        if data["code"] != code[2:]:
            raise ValueError("行情标的代码不符")
        rows = [line.split(",") for line in data["klines"]]
        name = data["name"]
    else:
        rows = [[r["day"], r["open"], r["close"]] for r in data]
        name = code
    values = {}
    for row in rows:
        d, p = date.fromisoformat(row[0]), float(row[2])
        if not math.isfinite(p) or p <= 0 or d.isoformat() in values:
            raise ValueError("收盘价或日期异常")
        if d < now.date() or (d == now.date() and (now.hour, now.minute) >= (15, 30)):
            values[d.isoformat()] = p
    if len(values) < 21:
        raise ValueError("有效日线少于 21 天")
    return dict(name=name, vendor=vendor, url=quote_url(code,vendor),
                prices=dict(sorted(values.items())), error="", read=now.isoformat(timespec="seconds"))


def quotes(cache, codes, now, fetch=download):
    def one(code):
        errors = []
        previous = cache.get(code, dict(name=code, prices={}))
        for vendor in ("新浪财经", "东方财富"):
            time.sleep(.25)
            try:
                q = parse_quote(fetch(quote_url(code, vendor)), code, now, vendor)
                if max(q["prices"]) < max(previous["prices"], default=""):
                    raise ValueError("日期早于已保存行情")
                if q["name"] == code:
                    q["name"] = previous["name"]
                return q
            except Exception as e:
                errors.append(f"{vendor} {str(e)[:65]}")
        return dict(previous, error=" / ".join(errors))
    with ThreadPoolExecutor(2) as pool:
        cache.update(zip(codes, pool.map(one, codes)))
