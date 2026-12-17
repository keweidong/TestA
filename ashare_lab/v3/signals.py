"""Point-in-time portfolio signals, with no access to forward returns."""
from .settings import *
from functools import lru_cache
from types import SimpleNamespace

@lru_cache(maxsize=1)
def signals():
    data=read(OUT/'finance.json')
    if data['source']!=tape().created:raise RuntimeError('数据不同步，需要刷新第三版财务因子')
    return SimpleNamespace(**{k:np.load(OUT/f'{k}.npy',mmap_mode='r',allow_pickle=False)
                             for k in ('pos','quality','cov','vol','beat','rid','index')})

def blend(pos,q,cov,weight):
    """Return full-market positions. Missing financials keep their original positions."""
    if weight==0:return np.asarray(pos)
    ranked=pos.copy()
    for j,base in enumerate(pos):
        use=np.flatnonzero(cov[j]&(base>0))
        if not len(use):continue
        # Mix a percentile score, not a probability. Redistribute only the eligible slots.
        v=(1-weight/100.)*(base[use]-.5)/int(base.max())+weight/100.*(1.-q[j,use].astype(float))
        perm=np.lexsort((base[use],v))
        ranked[j,use[perm]]=np.sort(base[use])
    return ranked

@lru_cache(maxsize=4)
def ordering(finance):
    x=signals()
    r=blend(x.pos,x.quality,x.cov,finance)
    # Cache the top 500 positions. At most 100 target names plus exclusions.
    top=np.zeros((len(r),min(500,r.shape[1])),'int32')
    for k,row in enumerate(r):
        ids=np.flatnonzero((row>0)&(row<=top.shape[1]))
        top[k,:]=-1
        top[k,row[ids]-1]=ids
    return r,top

def pick(held,row,top,excluded,p):
    n=p['size']
    banned=set(excluded)
    candidates=[s for s in held if s not in banned and row[s]>0]
    candidates.sort(key=lambda s:row[s])
    unranked=len(held)-len(candidates)-sum(s in banned for s in held)
    limit=max(1,int(n*p['rotate']//100))
    must=max(0,len(candidates)-limit)
    keep=[s for i,s in enumerate(candidates) if i<must or row[s]<=n*p['retain']][:n]
    chosen=set(keep)
    def fill(ids):
        for s in ids:
            if len(keep)>=n:break
            s=int(s)
            if s>=0 and s not in chosen and s not in banned:
                keep.append(s);chosen.add(s)
    fill(top)
    if len(keep)<n:
        ids=np.flatnonzero(row>0)
        fill(ids[np.argsort(row[ids])])
    keep.sort(key=lambda s:row[s])
    return keep,unranked

def risk_budget(market,p):
    if not p['risk']:return 1.
    close,ma,rv=market
    vol=np.clip(p['target_vol']*.01/max(.001,rv),.5,1.)
    return float(vol*(p['bear']*.01 if close<ma else 1.))

def weights(chosen,budget,vol,p):
    n=p['size']
    if not chosen:return {}
    if not p['risk']:return {s:1./n for s in chosen}
    v=np.maximum(vol[chosen].astype(float),.005)
    raw=np.clip(np.median(v)/v,2/3,1.5)
    # Limit each weight to 1.5 equal-weight slots and leave unused slots in cash.
    a=raw/raw.mean()
    for _ in range(len(raw)):
        capped=a>1.5
        if not capped.any():break
        a[capped]=1.5
        flex=a<1.5
        a[flex]*=(len(raw)-a[~flex].sum())/a[flex].sum()
    return {s:float(w*budget/n) for s,w in zip(chosen,a)}

def stop_reason(close,cost,high,p):
    if p['hard'] and close<=cost*(1-p['hard']/100.):return '成本止损'
    if p['trail'] and close<=high*(1-p['trail']/100.):return '移动止损'
    return None
