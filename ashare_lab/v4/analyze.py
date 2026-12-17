"""Paired rolling tests. Every drawdown is measured over a contiguous, rebased path."""
from .market import Market,execute
from .criteria import register,verdict
from .settings import *

def env(idx):
    _,r,v=idx
    return ('上行' if r>PLAN['trendBand'] else '下行' if r<-PLAN['trendBand'] else '震荡',
            '高波动' if v>=PLAN['volThreshold'] else '常态波动')

def measure(nav):
    nav=np.asarray(nav,float)
    if len(nav)<2:raise ValueError('区间不足')
    r=nav[-1]/nav[0]-1
    dd=np.min(nav/np.maximum.accumulate(nav)-1)
    return r,dd

def section(t,nav,a,b):
    if not 0<=a<b<len(t.date):raise ValueError('无效区间')
    r,dd=measure(nav[a:b+1,0])
    c,cd=measure(nav[a:b+1,1])
    ix,xd=measure(nav[a:b+1,2])
    trend,vol=env(t.index[a])
    return dict(a=int(a),b=int(b),start=t.date[a],end=t.date[b],days=int(b-a),r=num(r),dd=num(dd),
                c=num(c),cd=num(cd),ix=num(ix),xd=num(xd),delta=num(r-c),relief=num(dd-cd),
                win=bool(r>c),safe=bool(dd>cd),both=bool(r>c and dd>cd),trend=trend,vol=vol,
                prior=num(t.index[a,1]),rv=num(t.index[a,2]))

def group(key,rows):
    n=len(rows)
    def avg(k):return num(np.mean([r[k] for r in rows])) if n else None
    def med(k):return num(np.median([r[k] for r in rows])) if n else None
    return dict(key=key,n=n,wins=sum(r['both'] for r in rows),both=avg('both'),win=avg('win'),safe=avg('safe'),
                delta=med('delta'),relief=med('relief'),r=med('r'),c=med('c'),dd=med('dd'),cd=med('cd'),
                worst=min((r['delta'] for r in rows),default=None))
def groupings(rows):
    out=[group('全部',rows)]
    trends=['上行','震荡','下行'];vols=['常态波动','高波动']
    for label in trends+vols:
        out.append(group(label,[r for r in rows if label in (r['trend'],r['vol'])]))
    for label in trends:
        for vol in vols:
            out.append(group(label+' · '+vol,[r for r in rows if r['trend']==label and r['vol']==vol]))
    return out

def stats(a):
    p=a['path'];n=len(p)-1
    nav=np.array([r[1] for r in p])
    r,dd=measure(nav)
    trough=int(np.argmin(nav/np.maximum.accumulate(nav)))
    peak=int(np.argmax(nav[:trough+1]))
    ret=nav[1:]/nav[:-1]-1
    return dict(total=num(r),annual=num((1+r)**(242/n)-1),dd=num(dd),peak=p[peak][0],trough=p[trough][0],
                turn=num(a['turn']/len(a['rounds'])),annualTurn=num(a['turn']*242/n),
                cost=num(a['fees'],2),costRate=num(np.sum(np.diff([r[8] for r in p])/(nav[:-1]*POLICY['capital']))*242/n),
                vol=num(ret.std(ddof=1)*np.sqrt(242)),exposure=num(np.mean([r[4] for r in p[1:]])),
                number=num(np.mean([r[5] for r in p[1:]]),2),rounds=len(a['rounds']),orders=len(a['orders']),counts=a['counts'])

def paired(t,offset=0,surcharge=0,ledger=False):
    tapes=[];facts=[]
    cols=['信号日','执行日','证券代码','名称快照','方向','原因','结果','开盘价','成交或核销额','成本','折算股数','信号排名']
    for k,p in zip(('low','base'),(POLICY,CONTROL)):
        adj=dict(p,buyBps=p['buyBps']+surcharge,sellBps=p['sellBps']+surcharge)
        a=execute(t,adj,offset)
        facts.append(stats(a))
        tapes.append(np.asarray([r[1:9] for r in a['path']],dtype=float))
        if ledger:
            def rows():
                for d,e,s,*values in a['orders']:
                    code,name=t.stocks[s][:2]
                    if name and name.startswith(('=','@','+','-')):name="'"+name
                    yield [d,e,code,name,*values]
            pd.DataFrame(rows(),columns=cols).to_csv(OUT/f'{k}-orders.csv',encoding='utf-8-sig',index=False)
    low,base=tapes
    assert np.all(low[:,1]==base[:,1])
    nav=np.column_stack([low[:,0],base[:,0],low[:,1]])
    x,y=facts
    row=dict(offset=offset,surcharge=surcharge,start=t.date[offset],r=x['total'],c=y['total'],
             dd=x['dd'],cd=y['dd'],annual=x['annual'],baseAnnual=y['annual'],turn=x['turn'],baseTurn=y['turn'],
             both=x['total']>y['total'] and x['dd']>y['dd'])
    print('配对模拟',offset,surcharge,row['r'],row['c'],now(),flush=True)
    return row,nav,low,base,facts

def analyze():
    criteria=register()
    t=Market()
    walk=read(OUT/'walk.json');assert walk['protocol']==lock()['sha']
    assert len(t.date)==walk['days'] and t.date[-1]==BASE_DATE
    root,nav,low,base,facts=paired(t,ledger=True)
    end=len(t.date)-1
    daily=[dict(d=date,low=num(l[0],9),base=num(c[0],9),ix=num(l[1],9),ld=num(l[2]),bd=num(c[2]),
        lt=num(l[6]),bt=num(c[6]),ln=int(l[4]),bn=int(c[4]),lc=num(l[7],2),bc=num(c[7],2),
        prior=num(x[1]),rv=num(x[2])) for date,l,c,x in zip(t.date,low,base,t.index)]
    folds=[]
    for f in walk['folds']:
        a=t.date.index(f['first']);b=min(end,t.date.index(f['last'])+1)
        folds.append({**f,**section(t,nav,a,b),'complete':bool(f['last']!=t.date[-1])})
    assert sum(r['days'] for r in folds)==end and all(r['end']==s['start'] for r,s in zip(folds,folds[1:]))
    half=group('完整半年',[f for f in folds if f['complete']])
    windows={};buckets={}
    for length in PLAN['windowLengths']:
        rows=[section(t,nav,i,i+length) for i in range(0,len(t.date)-length,PLAN['stride'])]
        windows[str(length)]=rows
        buckets[str(length)]=groupings(rows)
    cut=t.date.index(LOCK_DATE)
    sel=int(np.searchsorted(t.date,'2023-01-01'))
    eras=[]
    for name,i,j in [('全期',0,end),('新增早期历史',0,cut),('原模型历史段',cut,sel),('原策略筛选段',sel,end)]:
        eras.append(dict(key=name,**section(t,nav,i,j)))
    stress=[root]+[paired(t,i)[0] for i in range(1,5)]+[paired(t,surcharge=10)[0]]
    result=verdict([half]+buckets[str(criteria['rule']['primaryLength'])])
    d=dict(created=now(),walkDate=walk['created'],plan=lock(),criteria=criteria,daily=daily,eras=eras,folds=folds,
           windows=windows,groups=buckets,low=facts[0],base=facts[1],stress=stress,verdict=result)
    for key,rows in [('daily',daily),('halfyears',folds),('eras',eras),('stress',stress),
                     ('windows',[x for data in windows.values() for x in data])]:
        pd.DataFrame(rows).to_csv(OUT/f'{key}.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'results.json',d)
    print('达标检验',result['passed'],result['fail'],now(),flush=True)
    return d
if __name__=='__main__':analyze()
