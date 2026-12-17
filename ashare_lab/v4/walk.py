"""Time-ordered folds: two years fit, one year calibration, six months frozen scoring."""
from .settings import *
from v2.models import stock_fit,scores
from concurrent.futures import ThreadPoolExecutor
import argparse,gc

def periods(end):
    for b in pd.date_range(FIRST,end,freq='6MS'):
        yield f"{b.year}H{1 if b.month==1 else 2}",tuple(np.datetime64((b+pd.DateOffset(months=v)).date(),'D') for v in (-36,-12,0,6))

def masks(tid,y,day,cutoffs):
    start,cal,test,end=np.searchsorted(day,cutoffs)
    valid=np.isfinite(y)
    tr=(tid>=start)&(tid+5<cal)&valid
    ca=(tid>=cal)&(tid+5<test)&valid
    te=(tid>=test)&(tid<end)
    if not (tr.any() and ca.any() and te.any()):raise ValueError('缺少训练、校准或预测样本')
    assert tid[tr].max()+5<tid[ca].min() and tid[ca].max()+5<tid[te].min()
    return tr,ca,te

def fit_one(job):
    key,b=job
    info=read(OUT/'universe.json')
    target=MODELS/key
    target.mkdir(parents=True,exist_ok=True)
    meta=read(TAPE/'metadata.json');days=np.asarray(meta['days'],'datetime64[D]')
    stamp=digest([info['created'],lock()['sha'],key])
    if (target/'fold.json').exists():
        r=read(target/'fold.json')
        if r['stamp']==stamp:return r
    yrs=range(int(str(b[0])[:4]),int(str(b[2])[:4])+1)
    def load(k):
        return np.concatenate([load_array(HISTORY/str(y),k) for y in yrs])
    t=load('tid');y=load('y')
    idx=masks(t,y,days,b)
    tr,ca,te=idx
    print('拟合',key,int(tr.sum()),int(ca.sum()),int(te.sum()),now(),flush=True)
    x=load('x')
    pred,z,params=stock_fit(x,y,idx,info['fields'],target/'model.txt')
    del x
    if not np.isfinite(pred+z).all():raise ValueError('预测缺失')
    # The base model is ranked by raw score. Its monotone calibration never selects stocks.
    tt=t[te];ss=load('sid')[te]
    rk=np.empty(len(tt),dtype='int16')
    bounds=edges(tt)
    assert np.array_equal(tt[bounds[:-1]],np.arange(tt[0],tt[-1]+1))
    for a,c in zip(bounds,bounds[1:]):
        sel=np.argsort(-z[a:c],kind='stable')
        rk[a:c][sel]=np.arange(1,c-a+1)
    np.savez(target/'predictions.npz',tid=tt,sid=ss,pos=rk,p=pred)
    def day_str(a):return str(days[int(a)])
    data=dict(stamp=stamp,fold=key,fitFirst=day_str(t[tr].min()),fitLast=day_str(t[tr].max()),
        fitThrough=day_str(t[tr].max()+5),calFirst=day_str(t[ca].min()),calLast=day_str(t[ca].max()),
        calThrough=day_str(t[ca].max()+5),first=day_str(tt[0]),last=day_str(tt[-1]),train=int(tr.sum()),
        cal=int(ca.sum()),test=int(te.sum()),count=len(bounds)-1,metrics=scores(y[te],pred),
        slope=params['cal'][1],settings=params,fields=info['fields'])
    dump(target/'fold.json',data)
    print('完成',key,data['metrics']['n'],'条已到期',now(),flush=True)
    return data

def train(workers=2):
    lock()
    data=read(TAPE/'metadata.json')
    days=data['days'];off=data['offset']
    jobs=list(periods(days[-1]))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        folds=list(ex.map(fit_one,jobs))
    size=len(days)-off,len(data['stocks'])
    rank=np.zeros(size,'int16')
    p=np.full(size,np.nan,'float32')
    rows=[]
    for record in folds:
        with np.load(MODELS/record['fold']/'predictions.npz') as rec:
            i=rec['tid']-off;s=rec['sid']
            assert np.all(rank[i,s]==0)
            rank[i,s]=rec['pos'];p[i,s]=rec['p']
        rows.append({**{k:v for k,v in record.items() if k not in ['settings','fields','metrics','stamp']},**record['metrics']})
    n=(rank>0).sum(1)
    assert n.min()>=100 and np.array_equal(n,rank.max(axis=1)) and sum(r['count'] for r in rows)==size[0]
    write_array(TAPE,'rank',rank)
    write_array(TAPE,'prob',p)
    dump(OUT/'walk.json',dict(created=now(),folds=rows,protocol=lock()['sha'],n=int(n.sum()),
       live=int(n[-1]),known=sum(r['n'] for r in rows),days=len(n),start=days[off],end=days[-1]))
    pd.DataFrame(rows).to_csv(OUT/'folds.csv',index=False,encoding='utf-8-sig')
    print('滚动预测完成',len(rows),int(n.sum()),now(),flush=True)

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--workers',type=int,choices=(1,2),default=2)
    train(arg.parse_args().workers)
