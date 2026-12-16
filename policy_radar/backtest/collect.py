"""Historical list and text snapshots. Never writes to the live radar data folder."""
import sys, time, json, gzip, csv, re, hashlib, random, threading, argparse
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit, urljoin
from collections import Counter
from lxml import html

HOME = Path(__file__).resolve().parent
sys.path.insert(0,str(HOME/"v1"))
import sources as src
from engine import SECTORS, INDEX

START="2021-12-18"
END="2026-12-15"
CST=timezone(timedelta(hours=8))
PAGES=HOME/"cache"/"pages"
TEXT=HOME/"cache"/"body"
MARKET=HOME/"data"
for path in (PAGES,TEXT,MARKET):
    path.mkdir(exist_ok=True,parents=True)
def now():
    return datetime.now(CST).isoformat(timespec="seconds")
def save(p,data):
    buf=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
    if p.name.endswith(".gz"):
        buf=gzip.compress(buf,compresslevel=5,mtime=0)
    tmp=p.with_suffix(p.suffix+".part")
    tmp.write_bytes(buf)
    tmp.replace(p)
def load(p):
    buf=p.read_bytes()
    return json.loads(gzip.decompress(buf) if p.name.endswith(".gz") else buf)
def table(p,fields,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

_lock=threading.Lock()
_next={}
def get(url):
    host=urlsplit(url).hostname or ""
    with _lock:
        ts=max(time.monotonic(),_next.get(host,0))
        _next[host]=ts+.52
    time.sleep(max(0,ts-time.monotonic()))
    return src.download(url)

def market_data():
    info=[]
    for code in [INDEX,*SECTORS.values()]:
        p=MARKET/f"{code}.csv"
        url=src.SINA.format(code).replace("datalen=100","datalen=1700")
        try:
            if not p.exists():
                raw=get(url)
                raw_records=json.loads(raw)
                seen=src.parse_quote(raw,code,datetime.now(CST),"新浪财经")["prices"]
                records=[r for r in raw_records if r['day'] in seen and "2021-10-01"<=r["day"]<= "2026-12-16"]
                if not records or records[-1]['day']<END:
                    raise ValueError('日线结束日期异常')
                table(p,["day","open","high","low","close","volume"],records)
            with p.open(encoding='utf-8-sig') as f:
                records=list(csv.DictReader(f))
            info.append(dict(code=code,url=url,first=records[0]['day'],last=records[-1]['day'],rows=len(records),hash=hashlib.sha256(p.read_bytes()).hexdigest()))
            print(code,len(records),records[0]['day'],records[-1]['day'],flush=True)
        except Exception as exc:
            print(code,'ERROR',str(exc),flush=True)
    table(MARKET/'prices_sources.csv',['code','first','last','rows','url','hash'],info)

def fetch_page(name,url,parser=None):
    p=PAGES/(src.identity(url)+'.json.gz')
    if p.exists() and not load(p).get("error"):
        return load(p)['items']
    try:
        s=get(url)
        if parser:
            result=parser(s,name,url)
        else:
            result=src.listing(name,date.fromisoformat("2026-12-16"),s)
        result=[dict(r,page=url) for r in result]
        save(p,dict(feed=name,url=url,ts=now(),items=result,sha=hashlib.sha256(s.encode()).hexdigest()))
        return result
    except Exception as exc:
        save(p,dict(feed=name,url=url,ts=now(),items=[],error=str(exc)))
        print('PAGE',name,url[-46:],str(exc),flush=True)
        return []

def index(name):
    urls=[src.FEEDS[name]]
    if name.startswith("发改委"):
        urls += [urls[0]+f"index_{i}.html" for i in range(1,17 if name=="发改委通知" else 5)]
    elif name.startswith("财政部"):
        urls += [urls[0]+f"index_{i}.htm" for i in range(1,20)]
    elif name=="人民银行":
        urls += [urls[0].replace("index.html",f"11040-{i}.html") for i in range(2,112)]
    result=[]
    for url in urls:
        result += fetch_page(name,url)
    return result

def page_data():
    return [load(p) for p in sorted(PAGES.glob("*.json.gz"))]
def entries():
    allrows=[]
    for r in page_data():
        allrows.extend(i for i in r['items'] if START<=i['date']<=END)
    return sorted(allrows,key=lambda r:(r["date"],list(src.FEEDS).index(r["source"]),r["url"]))

def body_one(row,retry=False):
    u=row["url"]
    p=TEXT/(src.identity(u)+".json.gz")
    if p.exists() and (not retry or load(p)['body']):
        return
    data=dict(url=u,ts=now(),body="",error="",parser="v1")
    try:
        raw=get(u)
        data['sha']=hashlib.sha256(raw.encode()).hexdigest()
        try:
            data["body"]=src.extract(raw)
        except Exception as exc:
            data["original_error"]=str(exc)
            root=html.fromstring(raw)
            for elem in root.xpath("//script|//style|//iframe|//noscript"):
                elem.drop_tree()
            nodes=root.xpath('//*[@id="UCAP-CONTENT" or @id="Zoom" or @id="Content" or @class="pages_content" or @class="article-content" or @class="TRS_UEDITOR" or @class="art_con" or @id="zoom" or @id="content" or @class="article_con" or @class="TRS_Editor" or @class="page_content"]')
            if nodes:
                node=max(nodes,key=lambda n:len(n.text_content()))
                text="\n".join(src.compact(t.text_content()) for t in node.xpath(".//p"))
                if len(text.strip())>=50:
                    data.update(body=text[:65000],parser="legacy")
            if not data["body"]:
                data['sample']=src.clean(root.text_content())[:200]
                data['regions']=[(n.get("id"),n.get("class"),len(n.text_content())) for n in root.xpath("//div|//td|//article") if len(n.text_content())>100][:18]
                raise
    except Exception as exc:
        data["error"]=str(exc)[:190]
    save(p,data)

def fetch_feed(name):
    rows=index(name)
    rows=[r for r in rows if START<=r['date']<=END]
    print(name,len(rows),'list done',flush=True)
    for n,r in enumerate(rows,1):
        body_one(r)
        if n%100==0:
            print(name,n,flush=True)
    print(name,"complete",flush=True)

def run(names):
    with ThreadPoolExecutor(max_workers=7) as pool:
        list(pool.map(fetch_feed,names))
if __name__=="__main__":
    if "market" in sys.argv:
        market_data()
    elif "retry" in sys.argv:
        rows={r['url']:r for r in entries()}
        grouped={}
        for r in rows.values():
            grouped.setdefault(urlsplit(r['url']).hostname,[]).append(r)
        def group(seq):
            for r in seq:
                body_one(r,True)
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(group,grouped.values()))
    else:
        run(list(src.FEEDS)[:6])
