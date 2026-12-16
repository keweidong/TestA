"""Locked V2 overlay. No labels, future quotes or fitted parameters enter these functions."""
from datetime import date, timedelta
import math
import re
from statistics import mean
from bisect import bisect_left

VERSION="2.0"
FACTORS=("预期差代理","落地强度","提前交易","市场环境","量价确认")
# Percentage points of score per unit factor. Absolute score is NOT a probability.
WEIGHTS={
    1:(10,10,15,30,35),
    3:(10,15,15,30,30),
    5:(15,20,15,25,25),
    10:(15,25,10,30,20),
    20:(15,35,10,30,10),
}
HORIZONS=tuple(WEIGHTS)
CALL={-1:"偏跌",0:"观望",1:"偏涨"}
def clip(x):
    return max(-1.,min(1.,x))

def references(docs,sector):
    refs=[]
    for d in docs:
        for h in d["hits"]:
            if h["sector"]==sector:
                refs.append({**{k:d[k] for k in ('id','date','source','title','url','stage')},
                             **{k:h[k] for k in ('label','score','points','direct','quote','why','chain','risk','omit','origin')}})
    return refs

def topic(ref):
    # Avoid comparing an FX reserve requirement with a general reduction.
    return (ref['label'],'外汇' if '外汇存款' in ref['quote'] else '')

def implementation(ref,body):
    quote=ref['quote']
    loc=body.find(quote)
    if loc<0:
        raise ValueError('政策片段无法在当时的正文中定位')
    left=re.split(r'[。；！?\n]',body[max(0,loc-75):loc])[-1]
    right=re.split(r'[。；！?\n]',body[loc+len(quote):loc+len(quote)+75])[0]
    local=left+quote+right
    q=bool(re.search(r'\d+(?:\.\d+)?(?:%|％|个百分点|个基点|亿元|万元|元/|元每|元以上|元以下)|减半征收',local))
    action=bool(re.search('下调|上调|提高|降低|印发实施|下达|拨付|予以补贴|给予补贴|取消|执行|享受|决定|批准|获批|贴息|减半征收',local))
    found=re.search(r'(?:(?:自|从|于))?(20\d\d)年(\d{1,2})月(\d{1,2})日(?:起|执行|实施|下调|降低|上调|施行)',local)
    effective=''
    if found:
        try:
            effective=date(*map(int,found.groups())).isoformat()
        except ValueError:
            pass
    tags=[t for yes,t in ((q,"明确数值"),(action,"执行动作"),(effective,"日期 "+effective)) if yes]
    return .25+.40*q+.20*action+.15*bool(effective),tags,effective,local

def novelty(ref,previous,archive,history_from,intensity):
    start=(date.fromisoformat(ref['date'])-timedelta(days=60)).isoformat()
    if history_from>start:
        return 0.,'披露前不足 60 日档案，按中性处理',[]
    prior=[p for p in previous if start<=p['date']<ref['date'] and topic(p)==topic(ref)
           and p['points']*ref['points']>0]
    ids=sorted({p['id'] for p in prior})
    formal=[p for p in prior if p['stage']=='正式发布']
    if not formal:
        if prior:
            return .25,'此前 60 日有同类表述，正式文件提供部分增量',ids
        return .5,'此前 60 日收录范围内未见同类表述，只给部分新意分',ids
    old=max(implementation(p,archive[p['id']]['body'])[0] for p in formal)
    gain=max(0.,intensity-old)
    return gain,f'此前同类正式条款最高强度 {old:.2f}，本次增量 {gain:.2f}',ids

def direction(values,horizon):
    score=round(sum(x*w for x,w in zip(values,WEIGHTS[horizon],strict=True)),5)
    return score,int(score>0)-int(score<0)

def forecast(day,sector,code,v1,refs,previous,archive,history_from,etf,benchmark,volumes):
    """Only price/volume keys <= day are read. Settle separately after generation."""
    if v1 not in (-1,1):
        raise ValueError("需要初版有方向的候选")
    eligible=[r for r in refs if r['date']<=day and r['direct'] and r['score']*v1>0]
    if not eligible:
        raise ValueError("缺少同向直接条款")
    # One lead clause prevents adding the same component twice through syndication.
    anchor=max(eligible,key=lambda r:(abs(r['score']),r['date'],r['id']))
    release=anchor['date']
    days=sorted(d for d in benchmark if d<=day)[-21:]
    if len(days)<21 or days[-1]!=day or any(not etf.get(d) or not benchmark.get(d) for d in days):
        raise ValueError('近 21 个交易日行情不完整')
    if any(abs(etf[b]/etf[a]-1)>.25 for a,b in zip(days,days[1:])):
        raise ValueError("近 20 日 ETF 价格出现异常跳变，暂停并核实折算")
    vol=[volumes.get(d,0) for d in days[-18:]]
    if any(not (math.isfinite(v) and v>0) for v in vol[-3:]) or sum(v>0 for v in vol[:-3])<12:
        raise ValueError("近 3 日成交量有缺失或此前 15 天有效样本少于 12 天")
    idx=bisect_left(days,release)-1
    if idx<5:
        raise ValueError('缺少披露前的价格')
    def ret(series,stop,lag):
        return 100*(series[days[stop]]/series[days[stop-lag]]-1.)
    def rel(stop,lag):
        return ret(etf,stop,lag)-ret(benchmark,stop,lag)
    pre=rel(idx,5)
    m5,m20=ret(benchmark,20,5),ret(benchmark,20,20)
    r3=rel(20,3)
    ratio=mean(vol[-3:])/mean(x for x in vol[:-3] if x>0)
    intensity,tags,effective,local=implementation(anchor,archive[anchor['id']]['body'])
    extra,reason,prior=novelty(anchor,previous,archive,history_from,intensity)
    age=(date.fromisoformat(day)-date.fromisoformat(release)).days
    distant=bool(effective and (date.fromisoformat(effective)-date.fromisoformat(day)).days>30)
    attenuation=2**(-age/5)*(.5 if distant else 1.)
    # Scale all contributions to the direction of ETF prices. A run-up only penalizes
    # a move that already agrees with the original signal, not an opposing move.
    factors=[
        (v1*extra*attenuation,reason),
        (v1*intensity*attenuation,('、'.join(tags) or '仅有一般措施')+f'。原始强度 {intensity:.2f}，两项政策因子时效系数 {attenuation:.2f}'+('（含远期折减）' if distant else '')),
        (-v1*max(0.,clip(v1*pre/4)),f"披露前截至 {days[idx]} 的 5 日，ETF 相对沪深 300 变化 {pre:+.2f} 个百分点。只扣减同向提前变动。"),
        ((clip(m5/3)+clip(m20/6))/2,f'截至判断日，沪深 300 近 5 日 {m5:+.2f}%，近 20 日 {m20:+.2f}%。'),
        (clip(r3/2)*min(1.,ratio/1.5),f'ETF 近 3 日相对沪深 300 变化 {r3:+.2f} 个百分点，日均量为此前 15 日有效均量的 {ratio:.2f} 倍。')
    ]
    values=[round(v,7) for v,_ in factors]
    calls={}
    for h in HORIZONS:
        score,side=direction(values,h)
        calls[str(h)]=dict(score=score,side=side,call=CALL[side])
    return dict(day=day,sector=sector,code=code,base=etf[day],v1=v1,version=VERSION,anchor=anchor['id'],release=release,
                refs=refs,prior=prior,local=local,details=[m for _,m in factors],values=values,
                inputs=dict(pre_end=days[idx],pre_start=days[idx-5],pre5=pre,csi5=m5,csi20=m20,rel3=r3,volume_ratio=ratio,
                            raw_intensity=intensity,change=extra,age=age,distant=distant,decay=attenuation),
                calls=calls)

def settle(event,calendar,prices):
    """Freeze each matured horizon. Keep actual price return distinct from the model."""
    day=event['day']
    i=bisect_left(calendar,day)
    if i==len(calendar) or calendar[i]!=day:
        return
    for k,a in event['calls'].items():
        h=int(k)
        if a.get('end') or i+h>=len(calendar):
            continue
        dates=calendar[i:i+h+1]
        if not all(prices.get(t) for t in dates):
            continue
        last=prices[dates[-1]]
        delta=last-event['base']
        a.update(end=dates[-1],last=last,actual=round(100*delta/event['base'],5),
                 v1hit=event['v1']*delta>0,hit=(a['side']*delta>0 if a['side'] else None))
