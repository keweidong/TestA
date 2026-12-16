"""Additional official agencies' paginated archive listings, mapped to the v1 filters."""
from collect import *

src.DOMAINS.add("zfxxgk.nea.gov.cn")
CSRC="https://www.csrc.gov.cn/searchList/a1a078ee0bc54721ab6b148884c784a8?_isAgg=true&_isJson=true&_pageSize=18&_template=index&_rangeTimeGte=&_channelName=&page="
NEA="https://www.nea.gov.cn/policy/ds_40d365c13659452aa06cdb7268d6192e.json"
NHSA="https://www.nhsa.gov.cn/col/col104/index.html"

def parse_nea(raw,name,url):
    results=[]
    for row in json.loads(raw)["datasource"]:
        stamp=row["publishTime"]
        if not START<=stamp[:10]<=END:
            continue
        title=src.clean(html.fromstring(row["showTitle"]).text_content())
        if not (re.search("关于|公告|印发",title) and re.search("通知|公告|意见|办法|方案|规定|指引|规则",title)):
            continue
        if "工资总额" in title or "解读" in title:
            continue
        link=src.canonical(url,row['publishUrl'])
        if urlsplit(link).hostname not in src.DOMAINS:
            continue
        results.append(dict(source=name,url=link,title=title,date=stamp[:10],stamp=stamp))
    return results

def parse_csrc(raw,name,url):
    results=[]
    for a in json.loads(raw)["data"]["results"]:
        title=src.clean(a['title'])
        stamp=a['publishedTimeStr']
        if not START<=stamp[:10]<=END:
            continue
        if "/csrc/c100028/c" not in a["url"] or not re.search("政策|办法|印发|发布|修改|意见|改革|制度|会议精神|公告|措施|规定|规则|试点|通知|指引", title):
            continue
        link=src.canonical(url,a["url"])
        results.append(dict(source=name,url=link,title=title,date=stamp[:10],stamp=stamp))
        # The regulator includes full HTML in its own listing API.
        rawbody=a.get('contentHtml') or ""
        if rawbody and len(a.get('content') or "")>=50:
            try:
                text=src.extract('<div class="detail-news">'+rawbody+'</div>')
                save(TEXT/(src.identity(link)+".json.gz"),dict(url=link,ts=now(),body=text,error="",parser="csrc-json",sha=hashlib.sha256(rawbody.encode()).hexdigest()))
            except Exception:
                pass
    return results

def parse_nhsa(raw,name,url):
    results=[]
    for record in re.findall(r'<record><!\[CDATA\[(.*?)\]\]></record>',raw,re.S):
        t=html.fromstring(record)
        links=t.xpath('.//a[contains(@href,"art_104_")]')
        if not links:continue
        link=links[0]
        stamp=src.clean(t.xpath('.//span')[-1].text_content())
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",stamp) and START<=stamp<=END:
            results.append(dict(source=name,url=src.canonical(url,link.get("href")),title=link.get("title"),date=stamp))
    if not results:
        raise ValueError('缺少记录')
    return results

def extend(key):
    if key=="csrc":
        rows=[r for page in range(1,49) for r in fetch_page("证监会",CSRC+str(page),parse_csrc)]
    elif key=="nea":
        rows=fetch_page("国家能源局",NEA,parse_nea)
    else:
        rows=fetch_page("国家医保局",NHSA,parse_nhsa)
    print(key,Counter(r["date"][:4] for r in rows),flush=True)
    grouped={}
    for r in rows:
        grouped.setdefault(urlsplit(r['url']).hostname,[]).append(r)
    def pull(seq):
        for i,r in enumerate(seq):
            body_one(r)
            if i%100==99:print(key,i+1,flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(pull,grouped.values()))
    print(key,"complete",flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(extend,["nea","csrc","nhsa"]))
