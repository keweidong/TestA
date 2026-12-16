"""Compare every daily close with Sohu and independently check each 5-session label."""
from archive import *
from replay import read

src.DOMAINS.add("q.stock.sohu.com")
def audit():
    path=MARKET/"crosscheck"
    path.mkdir(exist_ok=True)
    info,checks,diffs,verified=[],[],[],[]
    compare={}
    for code in [INDEX,*SECTORS.values()]:
        file=path/(code+'.csv')
        symbol=("zs_" if code==INDEX else "cn_")+code[2:]
        url=f"https://q.stock.sohu.com/hisHq?code={symbol}&start=20211001&end=20261215&stat=1&order=D&period=d&rt=json"
        if not file.exists():
            time.sleep(.45)
            body=json.loads(get(url))[0]
            assert body['status']==0
            series=[dict(day=q[0],close=float(q[2])) for q in body['hq'][::-1]]
            assert series and series[-1]['day']==END
            table(file,['day','close'],series)
        series=read(file)
        close={r['day']:float(r['close']) for r in series}
        compare[code]=close
        info.append(dict(code=code,source=url,n=len(close),sha=hashlib.sha256(file.read_bytes()).hexdigest()))
        prices=read(MARKET/(code+'.csv'))
        pairs=0
        count=0
        for r in prices:
            d=r['day']
            if d>END:continue
            x=float(r["close"])
            if d in close:
                pairs+=1
                # Sohu shows 2 decimals on the index and 3 on ETFs.
                if abs(x-close[d])<=(.00500001 if code==INDEX else .000001):
                    count+=1
                    continue
            diffs.append(dict(code=code,day=d,sina=x,sohu=close.get(d)))
        checks.append(dict(code=code,n=len([p for p in prices if p['day']<=END]),pairs=pairs,same=count))
        print(code,pairs,count,flush=True)
    table(path/"sources.csv",["code","source","n","sha"],info)
    table(OUT/"price_check.csv",["code","n","pairs","same"],checks)
    table(OUT/"differences.csv",["code","day","sina","sohu"],diffs)
    calendar=sorted(compare[INDEX])
    for r in read(OUT/"calls.csv"):
        start=r['day']
        t=calendar.index(start)
        end=calendar[t+5]
        c=compare[r["code"]]
        a,b=c.get(start),c.get(end)
        label=(b-a)*int(r["direction"])>0 if a and b else None
        matches=(a==float(r["base"]) and b==float(r["last"]) and end==r["end"] and str(label)==r["hit"])
        verified.append(dict(day=start,code=r["code"],end=end,base=a,final=b,hit=label,matches=matches))
    table(OUT/"verified_calls.csv",["day","code","end","base","final","hit","matches"],verified)
    print("verified",sum(r["matches"] for r in verified),len(verified),"diffs",len(diffs),flush=True)
if __name__=="__main__":
    audit()
