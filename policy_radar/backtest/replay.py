"""Run the exact v1 text, eligibility, score, price veto and settlement rules offline."""
from archive import *
from engine import WINDOW
from forecast import signal, price_context, settle
import math
from collections import defaultdict
from statistics import mean
from bisect import bisect_left,bisect_right
from functools import lru_cache
import numpy as np

WINDOW_START='2022-01-01'
MODES=['v1','lag','skip_missing','adjusted','same_clause','no_overlap','first_policy','fixed_days','next_open']
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def load_prices():
    adj=defaultdict(list)
    for r in read(MARKET/'adjustments.csv'):
        adj[r['code']].append((r['day'],float(r["s"]),float(r["u"])))
    markets=[{},{}]
    openings={}
    quality=[]
    calendar=[]
    for code in [INDEX,*SECTORS.values()]:
        raw,adjusted,op={},{},{}
        prev=None
        factors=sorted(adj[code] or [('1900-01-01',1.,0.)],reverse=True)
        for row in read(MARKET/(code+".csv")):
            d=row["day"]
            if d>END:continue
            date.fromisoformat(d)
            assert d not in raw and (not prev or d>prev)
            p=float(row["close"])
            assert math.isfinite(p) and p>0
            raw[d]=p
            op[d]=float(row["open"])
            _,s,u=next(f for f in factors if f[0]<=d)
            adjusted[d]=round(p*s+u,9)
            if prev and (abs(p/raw[prev]-1)>.123 or float(row['volume'])<=0):
                quality.append(dict(day=d,code=code,volume=row["volume"],raw=round(p/raw[prev]-1,8),
                                    adjusted=round(adjusted[d]/adjusted[prev]-1,8),s=s,u=u))
            prev=d
        if code==INDEX:
            calendar=list(raw)
        assert list(raw)==[d for d in calendar if d>=min(raw)], code
        markets[0][code]=dict(prices=raw,error='',vendor="新浪财经")
        markets[1][code]=dict(prices=adjusted,error='',vendor="新浪财经")
        openings[code]=op
    table(OUT/'price_flags.csv',["day","code","volume","raw","adjusted","s","u"],quality)
    return calendar,markets,openings

def dated_docs(archive,cal):
    # Determine a release's availability only from its public list date/time. No reviews.
    by_date=defaultdict(list)
    for p in archive:
        published=date.fromisoformat(p["date"])
        day0=analyze(p,published,{})
        if not (day0["hits"] or day0["error"]):
            continue
        for j in range(WINDOW):
            when=published+timedelta(days=j)
            t=when.isoformat()
            if t not in cal: continue
            if j==0 and p.get("stamp","")[11:19]>"18:30:00":continue
            a=day0 if j==0 else analyze(p,when,{})
            by_date[t].append(a)
    return by_date

def collapse_clauses(docs):
    """Sensitivity only. Count an identical matched snippet once per day and sector."""
    seen=set()
    result=[]
    for d in docs:
        hits=[]
        for h in d["hits"]:
            key=(d["date"],h["sector"],h["label"],h["points"],h["quote"])
            if not h["score"] or key not in seen:
                hits.append(h)
            if h["score"]:
                seen.add(key)
        result.append(dict(d,hits=hits))
    return result

def assess(i,cal,market,docs,ignore=False,lag=False):
    t=cal[i]
    used=[a for a in docs if not lag or a["date"]<t]
    failures=[d["id"] for d in used if d["error"]]
    warning="近期文件正文有缺失，等待核对原文。" if failures and not ignore else ""
    # Limit the model's price data to 21 closes ending on t, independent of any label.
    view={k:dict(prices={s:v['prices'][s] for s in cal[i-20:i+1] if s in v["prices"]},error="") for k,v in market.items()}
    rows=[]
    for sector,code in SECTORS.items():
        ctx=price_context(view,code,t)
        a=signal(sector,used,ctx,warning)
        relevant=[(d,h) for d in used for h in d["hits"] if h["sector"]==sector and h["score"]]
        assert all(0<=d["age"]<WINDOW and d["date"]<=t for d,h in relevant)
        if not ctx["close"]:status="行情不足"
        elif warning:status="正文缺口"
        elif a["direction"]:status="有方向"
        elif not relevant:status="无计分政策"
        elif "相互抵消" in a["reason"]:status="正负抵消"
        elif "间接" in a["reason"]:status="仅间接"
        elif "门槛" in a["reason"]:status="分数偏弱"
        else:status="行情否决"
        assert (status=="有方向")==bool(a["direction"])
        direct=[d["id"] for d,h in relevant if h['direct'] and h['score']*a['direction']>0]
        rows.append(dict(day=t,sector=sector,code=code,base=ctx["close"],score=a["score"],direction=a["direction"],
            call=a["call"],status=status,reason=a["reason"],used=a["used"],count=a["count"],error=ctx["error"],
            move=ctx["move"],benchmark5=ctx["market"],ids="|".join(a["ids"]),direct_ids="|".join(direct),
            evidence=" / ".join(d["date"]+" "+h["label"] for d,h in relevant),missing="|".join(failures),
            index=i,year=t[:4]))
    return rows

def score_observations(rows,cal,market,openings):
    # Label only after all v1 calls have been emitted.
    picks=[row for row in rows if row["direction"]]
    settle(picks,market)
    for r in rows:
        i=r['index']
        if r["error"] or i+5>=len(cal):
            r['valid']=False
            assert r.get("hit") is None
            continue
        assert r['day']==cal[i]
        end=cal[i+5]
        p=market[r["code"]]["prices"]
        assert all(s in p for s in cal[i:i+6])
        r["valid"]=True
        delta=p[end]-r['base']
        realized=round(100*delta/r["base"],4)
        if r['direction']:
            assert r["end"]==end and r['last']==p[end] and r['hit']==(delta*r["direction"]>0)
        else:
            r.update(end=end,last=p[end],actual=realized)
        r.update(up=delta>0,down=delta<0,flat=delta==0,open1=openings[r['code']][cal[i+1]])
    return [r for r in picks if r["valid"]]

def grouped(calls):
    earliest=set()
    last={}
    nonoverlap=[]
    first=[]
    for r in calls:
        if last.get(r['code'],-100)+5<=r['index']:
            last[r['code']]=r['index']
            nonoverlap.append(r)
        trigger={(r["sector"],k) for k in r["direct_ids"].split("|") if k}
        assert trigger
        if trigger-earliest:
            first.append(r)
            earliest.update(trigger)
    return nonoverlap,first

def boot(calls,calendar,block=20,reps=5000):
    # Circular blocks of sessions. Retain every sector for each sampled date.
    if not calls:return [None]*4
    idx={day:i for i,day in enumerate(calendar)}
    n=len(calendar)
    vals=np.zeros((n,3),dtype=np.int32)
    for row in calls:
        vals[idx[row["day"]]]+=[1,int(row["hit"]),int(row["up"])]
    rng=np.random.default_rng(20261216)
    k,tail=divmod(n,block)
    pref=np.concatenate([np.zeros((1,3),dtype=np.int32),np.cumsum(np.tile(vals,(2,1)),axis=0)],axis=0)
    starts=rng.integers(0,n,(reps,k+1))
    bins=(pref[starts[:,:k]+block]-pref[starts[:,:k]]).sum(axis=1)
    bins+=pref[starts[:,k]+tail]-pref[starts[:,k]]
    count,hits,ups=bins[bins[:,0]>0].T
    return [round(float(x),6) for v in (hits/count,(hits-ups)/count) for x in np.quantile(v,[.025,.975])]

def rate(a,b):
    return round(a/b,7) if b else None

def stats(calls):
    n=len(calls)
    plus=[r for r in calls if r['direction']==1]
    minus=[r for r in calls if r['direction']==-1]
    yes=sum(r["hit"] for r in calls)
    ups=sum(r["up"] for r in calls)
    downs=sum(r["down"] for r in calls)
    return dict(n=n,days=len(set(r['day'] for r in calls)),hits=yes,accuracy=rate(yes,n),
                up_n=len(plus),up_hits=sum(r['hit'] for r in plus),
                down_n=len(minus),down_hits=sum(r['hit'] for r in minus),
                actual_up=ups,actual_down=downs,flat=n-ups-downs,
                always_up=rate(ups,n),advantage=rate(yes-ups,n),
                momentum_n=sum(r["move"]!=0 for r in calls),
                momentum_hits=sum((r["move"]>0 and r["up"]) or (r["move"]<0 and r["down"]) for r in calls),
                unique_docs=len({k for r in calls for k in r['direct_ids'].split('|') if k}),
                sectors=len({r["sector"] for r in calls}))

def run():
    archive=load(MARKET/"policies.json.gz")
    calendar,markets,openings=load_prices()
    raw,adjusted=markets
    start=bisect_left(calendar,WINDOW_START)
    times=range(start,len(calendar))
    by_date=dated_docs(archive,set(calendar))
    out={}
    for name,prices in [('v1',raw),('lag',raw),('skip_missing',raw),('adjusted',adjusted),('same_clause',raw)]:
        articles=by_date if name!='same_clause' else {t:collapse_clauses(by_date[t]) for t in calendar}
        all_rows=[r for i in times for r in assess(i,calendar,prices,articles[calendar[i]],name=='skip_missing',name=='lag')]
        picks=score_observations(all_rows,calendar,prices,openings)
        if name=="v1":
            full=all_rows
        out[name]=picks
    out['no_overlap'],out['first_policy']=grouped(out['v1'])
    # A stricter sample avoids overlapping 5-day horizons even across sectors.
    fixed=[]
    until=0
    for r in out["v1"]:
        if r["index"]>=until:
            fixed.append(r)
            until=r["index"]+5
    out["fixed_days"]=fixed
    out["next_open"]=[dict(r,base=r["open1"],hit=(r["last"]-r["open1"])*r["direction"]>0,
        actual=round(100*(r["last"]/r["open1"]-1),4),up=r["last"]>r["open1"],down=r["last"]<r["open1"],
        flat=r["last"]==r["open1"]) for r in out['v1'] if r["open1"]>0]
    for r in full:
        r['first_policy']=r in out['first_policy']
        r['no_overlap']=r in out['no_overlap']
    rowkeys=list(full[0])+[k for k in ('end','last','actual','hit','up','down','flat','open1') if k not in full[0]]
    table(OUT/"all_days.csv",rowkeys,full)
    table(OUT/"calls.csv",rowkeys,out['v1'])
    comparison=[dict(mode=mode,**r) for mode,rows in out.items() for r in rows]
    table(OUT/"scenarios.csv",["mode",*rowkeys],comparison)
    pool=[r for r in full if r['valid']]
    summary=[]
    for label,years in [('全部','2022 2023 2024 2025 2026'),('完整年度','2022 2023 2024 2025')]+[(str(i),str(i)) for i in range(2022,2027)]:
        base=[r for r in pool if r['year'] in years]
        cal=[t for t in calendar[start:-5] if t[:4] in years]
        for name,rows in out.items():
            scored=[r for r in rows if r["year"] in years]
            st=stats(scored)
            s=dict(period=label,mode=name,eligible=len(base),coverage=rate(len(scored),len(base)),**st)
            if label in ("全部","完整年度"):
                low,high,dlo,dhi=boot(scored,cal)
                s.update(lo=low,hi=high,advantage_lo=dlo,advantage_hi=dhi)
            summary.append(s)
            if label in ("全部","完整年度") or name=="v1":
                print(label,name,st['hits'],st["n"],st['accuracy'],'baseline',st['actual_up'],'long/short',st['up_n'],st['down_n'],flush=True)
    sector_stats=[]
    for sector,code in SECTORS.items():
        scored=[r for r in out["v1"] if r["sector"]==sector]
        sub=[r for r in pool if r["sector"]==sector]
        sector_stats.append(dict(sector=sector,code=code,eligible=len(sub),coverage=rate(len(scored),len(sub)),**stats(scored)))
    for filename,rows in [("summary",summary),("by_sector",sector_stats)]:
        table(OUT/(filename+".csv"),list(rows[0]),rows)
    extra=dict(archive=len(archive),missing=sum(bool(x["error"]) for x in archive),first_day=calendar[start],
               last_day=calendar[-6],last_close=calendar[-1],eligible=len(pool),time_count=len(calendar[start:-5]),
               warmup=sum(x["date"]<WINDOW_START for x in archive),pending=sum(r["direction"]!=0 and not r["valid"] for r in full),
               status=Counter(r['status'] for r in pool),price_gap=len(calendar[start:-5])*len(SECTORS)-len(pool),
               sources=Counter(r['source'] for r in archive),
               summary=summary,sectors=sector_stats,calls=out['v1'])
    save(OUT/"audit.json",extra)
    print("eligible",extra["eligible"],extra["status"],"pending",extra['pending'])
    return extra

if __name__=="__main__":
    run()
