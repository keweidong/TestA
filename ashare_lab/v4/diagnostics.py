"""Secondary checks after the fixed comparison. They do not enter the acceptance test."""
from .analyze import *
def bootstrap(nav,block=63,n=5000,seed=42026):
    # Circular moving blocks preserve paired daily dependence within each block.
    ret=np.diff(np.log(np.asarray(nav,dtype=float)),axis=0)
    rng=np.random.default_rng(seed);N=len(ret);samples=[]
    for i in range(0,n,50):
        start=rng.integers(N,size=(min(n-i,50),int(np.ceil(N/block)),1))
        idx=((start+np.arange(block))%N).reshape(len(start),-1)[:,:N]
        logpath=np.cumsum(ret[idx],axis=1)
        annual=np.expm1(logpath[:,-1,:]*(242/N))
        peak=np.maximum(0,np.maximum.accumulate(logpath,axis=1))
        dd=np.expm1((logpath-peak).min(axis=1))
        samples.append(np.column_stack((annual[:,0]-annual[:,1],dd[:,0]-dd[:,1])))
    s=np.concatenate(samples)
    def interval(d):return [num(x) for x in np.quantile(d,[.025,.5,.975])]
    return dict(block=block,n=n,seed=seed,annual=interval(s[:,0]),dd=interval(s[:,1]))
def extra(t,opt,r=None):
    a,b=[execute(t,dict(p,**opt)) for p in (POLICY,CONTROL)]
    x,y=stats(a),stats(b)
    result=dict(annual=x['annual'],baseAnnual=y['annual'],dd=x['dd'],cd=y['dd'],turn=x['turn'],baseTurn=y['turn'],
                maxN=max(int(z[5]) for z in a['path']),maxBase=max(int(z[5]) for z in b['path']))
    if r is not None:
        nav=np.column_stack(([v[1] for v in a['path']],[v[1] for v in b['path']],t.bench))
        def repeat(rows):
            return [section(t,nav,w['a'],w['b']) for w in rows]
        halves=repeat([f for f in r['folds'] if f['complete']])
        windows=repeat(r['windows']['63'])
        result['criteria']=verdict([group('完整半年',halves)]+groupings(windows))
        pd.DataFrame(halves+windows).to_csv(OUT/'strict50.csv',encoding='utf-8-sig',index=False)
    return result
def diagnostics():
    r=read(OUT/'results.json');t=Market()
    d=pd.DataFrame(r['daily'])
    report=dict(created=now(),source=r['created'],maxN=int(d.ln.max()),above=int(sum(d.ln>50)),maxBase=int(d.bn.max()),
                free=extra(t,dict(buyBps=0,sellBps=0)),limited=extra(t,dict(strict_cap=True),r),
                resample=bootstrap(d[['low','base']]))
    assert report['limited']['maxN']<=50 and report['limited']['maxBase']<=50
    print(report,flush=True)
    dump(OUT/'checks.json',report)
if __name__=='__main__':diagnostics()
