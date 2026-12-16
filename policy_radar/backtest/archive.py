"""Merge point-in-time public dates, keeping the original list and a deduplication ledger."""
from collect import *
from engine import analyze

OUT=HOME/"results"
OUT.mkdir(exist_ok=True)
def merge():
    rows=entries()
    grouped,archive={},{}
    for source in sorted(rows,key=lambda r:(r.get("stamp",r["date"]+" 00:00:00")[:10],
                                            (r.get("stamp","")[11:19]>"18:30:00"))):
        url=source["url"]
        k=src.identity(url)
        title=src.slug(source["title"])
        when=date.fromisoformat(source["date"])
        matches=grouped.setdefault(title,[])
        key=k if k in archive else next((v for v in matches if abs((when-date.fromisoformat(archive[v]["date"])).days)<=7),k)
        source['id']=key
        source["dedup"]="keep" if key not in archive else ("url" if key==k else "title7")
        if key not in archive:
            matches.append(key)
            body=load(TEXT/(k+".json.gz"))
            assert body["url"]==url
            archive[k]=dict(**source,first=body["ts"],body=body["body"],error=body["error"],
                            parser=body["parser"],redirect=body.get("redirect",""),
                            sha256=hashlib.sha256(body["body"].encode()).hexdigest())
    table(MARKET/"listings.csv",["id","source","date","stamp","title","url","page","dedup"],rows)
    table(MARKET/"index_pages.csv",["feed","url","ts","note","error","sha","n"],[dict(r,n=len(r["items"])) for r in page_data()])
    save(MARKET/"policies.json.gz",list(archive.values()))
    print(len(rows),Counter(r["dedup"] for r in rows),len(archive),Counter(x["source"] for x in archive.values() if x["error"]))
    return list(archive.values())

def catalog(archive):
    entries,pol=[],[]
    for r in archive:
        a=analyze(r,date.fromisoformat(r["date"]),{})
        pol.append(dict(r,stage=a["stage"],length=len(r["body"]),sectors=" / ".join(h["sector"] for h in a["hits"])))
        for h in a["hits"]:
            entries.append(dict(date=r["date"],source=r['source'],id=r['id'],title=r['title'],stage=a["stage"],effective=a["effective"],
                                sector=h["sector"],points=h["points"],direct=h["direct"],label=h["label"],
                                quote=h["quote"],risk=h["risk"],url=r['url']))
    table(MARKET/"policies.csv",["id","date","stamp","source","title","url","redirect","stage","sectors","length","error","parser","sha256"],pol)
    table(OUT/"rule_matches.csv",["id","date","source","title","stage","effective","sector","points","direct","label","quote","risk","url"],entries)
    print("hits",len(entries),len(set(r["id"] for r in entries)))
if __name__=="__main__":
    assert not any(r.get("error") for r in page_data())
    catalog(merge())
