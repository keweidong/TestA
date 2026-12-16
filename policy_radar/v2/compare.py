"""Recreate v1 triggers from archived releases and closes. Do not import any past labels as inputs."""
from pathlib import Path
from collections import defaultdict
import sys, json, hashlib
from datetime import date
import numpy as np

HERE=Path(__file__).resolve().parent
BT=HERE.parent/'backtest'
sys.path.insert(0,str(BT))
from replay import load,read,analyze,dated_docs,assess,WINDOW_START,INDEX,SECTORS,table,MARKET,END
from model import HORIZONS,FACTORS,WEIGHTS,CALL,VERSION,forecast,references,settle,direction

RESULTS=HERE/'results'
RESULTS.mkdir(exist_ok=True)
CUT='2026-12-15'
assert CUT==END
MODEL_SHA='cee2fea7df199612f71802c1c14661e48a73d667527889d247be1bf5e6c81198'
def gather():
    raw=load(MARKET/'policies.json.gz')
    archive={p['id']:p for p in raw}
    prices,volume={},{}
    for code in [INDEX,*SECTORS.values()]:
        rows=read(MARKET/(code+'.csv'))
        prices[code]=dict(error='',prices={r['day']:float(r['close']) for r in rows if r['day']<=CUT})
        volume[code]={r['day']:float(r['volume']) for r in rows if r['day']<=CUT}
    ix=prices[INDEX]['prices']
    cal=sorted(ix)
    assert cal[-1]==CUT
    # Only old disclosures are used for the novelty baseline, never a future revision.
    docs=dated_docs(raw,set(cal))
    library=defaultdict(list)
    for p in raw:
        d=analyze(p,date.fromisoformat(p['date']),{})
        for s in {h['sector'] for h in d['hits']}:
            library[s].extend(references([d],s))
    signals=[]
    valid={}
    for i,day in enumerate(cal):
        if day<WINDOW_START:continue
        rs=assess(i,cal,prices,docs[day])
        valid[day]=sum(not r['error'] for r in rs)
        for r in rs:
            if not r['direction']: continue
            s,code=r['sector'],r['code']
            refs=[p for p in references(docs[day],s) if p['score']]
            look=cal[i-20:i+1]
            etf={t:prices[code]['prices'][t] for t in look}
            bench={t:ix[t] for t in look}
            vol={t:volume[code][t] for t in look}
            prior=[p for p in library[s] if p['date']<day]
            view={p['id']:archive[p['id']] for p in prior+refs}
            event=forecast(day,s,code,r['direction'],refs,prior,view,'2021-12-18',etf,bench,vol)
            event.update(index=i,v1reason=r['reason'],v1score=r['score'])
            signals.append(event)
    return raw,signals,prices,cal,valid

def intervals(pairs,days,h):
    # Paired, circular blocks of sessions preserve contemporaneous sectors and clustered releases.
    if not pairs:return {}
    lookup={t:i for i,t in enumerate(days)}
    n=len(days)
    daily=np.zeros((n,3),dtype=np.int32)
    for e,q in pairs:
        daily[lookup[e['day']]] += (1,int(q['hit']),int(q['v1hit']))
    cumulative=np.vstack((np.zeros((1,3),dtype=int),np.cumsum(np.tile(daily,(2,1)),axis=0)))
    rng=np.random.default_rng(20261216)
    block=20
    k,tail=divmod(n,block)
    start=rng.integers(n,size=(5000,k+1))
    rows=(cumulative[start[:,:k]+block]-cumulative[start[:,:k]]).sum(axis=1)
    rows+=cumulative[start[:,k]+tail]-cumulative[start[:,k]]
    counts,hits,old=rows[rows[:,0]>0].T
    out={}
    for label,x in [('v2',hits/counts),('v1',old/counts),('gap',(hits-old)/counts)]:
        out[label+'_low'],out[label+'_high']=[round(float(v),7) for v in np.quantile(x,[.025,.975])]
    return out

def subselect(events,h,mode):
    pairs=[]
    seen=set()
    latest={}
    for e in events:
        q=e['calls'][str(h)]
        if 'end' not in q or not q['side']:continue
        if mode=='first':
            key=(e['sector'],e['anchor'])
            if key in seen:continue
            seen.add(key)
        if mode=='separate':
            if e['day']<latest.get(e['sector'],''):continue
            latest[e['sector']]=q['end']
        if mode=='early' and e['day'][:4]>'2025':continue
        if mode=='recent' and e['day'][:4]<'2025':continue
        if mode.isnumeric() and e['day'][:4]!=mode:continue
        if mode=='open':
            a=e['open1']
            delta=q['last']-a
            q=dict(q,v1hit=delta*e['v1']>0,hit=delta*q['side']>0,actual=round(100*delta/a,5))
            e=dict(e,base=a)
        pairs.append((e,q))
    return pairs

def describe(pairs,h,mode):
    n=len(pairs)
    old=sum(c['v1hit'] for e,c in pairs)
    new=sum(c['hit'] for e,c in pairs)
    def rate(i):return i/n if n else None
    return dict(mode=mode,h=h,n=n,v1=rate(old),v2=rate(new),v1hits=old,v2hits=new,gap=rate(new-old),
                up=rate(sum(c['last']>e['base'] for e,c in pairs)),flat=sum(c['last']==e['base'] for e,c in pairs),
                upcalls=sum(c['side']==1 for e,c in pairs),downcalls=sum(c['side']==-1 for e,c in pairs),
                kept=sum(c['side']==e['v1'] for e,c in pairs),
                improved=sum(c['hit'] and not c['v1hit'] for e,c in pairs),
                harmed=sum(c['v1hit'] and not c['hit'] for e,c in pairs))

def crosscheck(events,calendar):
    other={code:{r['day']:float(r['close']) for r in read(MARKET/'crosscheck'/(code+'.csv'))}
        for code in [INDEX,*SECTORS.values()]}
    days=sorted(other[INDEX])
    assert days==calendar
    verified=[]
    for e in events:
        i=days.index(e['day'])
        for h in HORIZONS:
            q=e['calls'][str(h)]
            if i+h>=len(days):
                assert 'end' not in q
                continue
            t=days[i+h]
            a=other[e['code']][e['day']]
            b=other[e['code']][t]
            assert q['end']==t and e['base']==a and q['last']==b
            assert q['v1hit']==((b-a)*e['v1']>0)
            assert (q['hit']==((b-a)*q['side']>0)) if q['side'] else q['hit'] is None
            verified.append(dict(day=e['day'],code=e['code'],h=h,end=t,start=a,close=b,verified=True))
    table(RESULTS/'price_check.csv',list(verified[0]),verified)
    return len(verified)

def save_csv(name,rows):
    table(RESULTS/name,list(rows[0]),rows)

def run():
    assert hashlib.sha256((HERE/'model.py').read_bytes()).hexdigest()==MODEL_SHA
    raw,events,market,cal,valid=gather()
    print("Sealed signal count",len(events),flush=True)
    # Only now are subsequent prices used.
    opens={code:{r['day']:float(r['open']) for r in read(MARKET/(code+'.csv')) if r['day']<=CUT}
           for code in SECTORS.values()}
    for e in events:
        settle(e,cal,market[e['code']]['prices'])
        if e['index']+1<len(cal):
            e['open1']=opens[e['code']][cal[e['index']+1]]
            assert e['open1']>0
    checked=crosscheck(events,cal)
    check5={(e['day'],e['sector']):(e['v1'],e['calls']['5']['v1hit']) for e in events if 'end' in e['calls']['5']}
    assert check5=={(r['day'],r['sector']):(int(r['direction']),r['hit']=='True') for r in read(BT/'results/calls.csv')}
    summary=[]
    for mode in ['all','separate','first','early','recent','open','2022','2023','2024','2025','2026']:
        for h in HORIZONS:
            pairs=subselect(events,h,mode)
            stat=describe(pairs,h,mode)
            if mode=='all':
                days=[t for t in cal[:-h] if t in valid]
                stat.update(last=days[-1],eligible=sum(valid[t] for t in days),
                            pending=sum('end' not in e['calls'][str(h)] for e in events),
                            **intervals(pairs,days,h))
            if mode in ('all','first','separate','early','recent'):
                print(mode,h,stat['n'],stat['v1hits'],stat['v2hits'],stat['upcalls'],stat['improved'],stat['harmed'],stat.get('gap_low'),stat.get('gap_high'))
            summary.append(stat)
    save_csv('summary.csv',summary)
    diagnostics=[]
    for h in HORIZONS:
        pairs=subselect(events,h,'all')
        for label,skip in [('完整二版',()),('仅市场与量价',(0,1,2))]+[('去掉'+name,(j,)) for j,name in enumerate(FACTORS)]:
            success=tie=0
            for e,a in pairs:
                x=[0 if j in skip else v for j,v in enumerate(e['values'])]
                _,side=direction(x,h)
                tie+=side==0
                success+=side*(a['last']-e['base'])>0
            diagnostics.append(dict(h=h,scenario=label,n=len(pairs),hit=success,ties=tie,accuracy=success/len(pairs)))
    save_csv('factor_checks.csv',diagnostics)
    detail=[]
    factors=[]
    for e in events:
        ref=next(p for p in e['refs'] if p['id']==e['anchor'])
        fields={'判断日':e['day'],'板块':e['sector'],'代表ETF':e['code'],'初版方向':CALL[e['v1']]}
        factors.append({**fields,'披露日':ref['date'],'主文件ID':ref['id'],'此前同类文件':'|'.join(e['prior']),
                        **dict(zip(FACTORS,e['values'])),**e['inputs'],'标题':ref['title'],'触发片段':ref['quote'],
                        '传导链路':' → '.join(ref['chain']),'关注风险':ref['risk'],'原文':ref['url']})
        for h in HORIZONS:
            a=e['calls'][str(h)]
            def flag(k):return '待到期' if 'end' not in a else '未判断' if a[k] is None else '是' if a[k] else '否'
            detail.append({**fields,'交易日数':h,'二版方向':a['call'],'二版合计分':a['score'],'起始收盘':e['base'],
                '到期日':a.get('end',''),'到期收盘':a.get('last',''),'实际涨跌幅(%)':a.get('actual',''),
                '初版命中':flag('v1hit'),'二版命中':flag('hit'),'次日开盘':e.get('open1',''),
                '次日开盘起涨跌幅(%)':round(100*(a['last']/e['open1']-1),5) if 'end' in a else '',
                **{name+'贡献':round(w*v,6) for name,w,v in zip(FACTORS,WEIGHTS[h],e['values'])},
                '主文件':ref['title'],'传导链路':' → '.join(ref['chain']),'官方原文':ref['url']})
    save_csv('逐笔对比.csv',detail)
    save_csv('五项因子.csv',factors)
    sectors=[]
    for sector in SECTORS:
        for h in HORIZONS:
            pairs=[(e,c) for e,c in subselect(events,h,'all') if e['sector']==sector]
            sectors.append(dict(sector=sector,**describe(pairs,h,'all')))
    save_csv('sector.csv',sectors)
    counts=dict(total=len(raw),missing=sum(bool(p['error']) for p in raw),sources=len(set(p['source'] for p in raw)),
                sectors=len(SECTORS),checked=checked,cut=CUT,begin=WINDOW_START,signal_days=len(set(e['day'] for e in events)))
    payload=dict(events=events,summary=summary,counts=counts,sha=MODEL_SHA,diagnostics=diagnostics)
    (RESULTS/'history.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    print('Verified',checked,'settlements')

if __name__=='__main__':run()
