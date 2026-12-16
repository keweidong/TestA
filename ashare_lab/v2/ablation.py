"""Leave one variable out of each year's market logit or relative GBM. Refit from scratch."""
from .models import *
from concurrent.futures import ThreadPoolExecutor
import argparse,hashlib

def run(workers=1):
    m=read(OUT/'models.json')
    run_id=hashlib.sha256((OUT/'models.json').read_bytes()).hexdigest()[:12]
    cache=OUT/'ablation'/run_id
    cache.mkdir(exist_ok=True,parents=True)
    meta,cal,stocks,micro,macro,x,t,sid,r=panel()
    day=cal.trade_date.to_numpy('datetime64[D]')
    rel=rank_panel(x,t,r)
    mi=cal.tid.to_numpy()
    mx=cal[macro].to_numpy('float64')
    my=np.where(cal.fwd.notna(),cal.fwd>0,np.nan)
    result={}
    print('剔除实验',run_id,now(),flush=True)
    for f in m['folds']:
        year=f['year']
        idx=partition(t,year,day,np.isfinite(rel))
        te=idx[2]
        mte=partition(mi,year,day,np.isfinite(my))[2]
        mtr=(mi+PERIOD<mi[mte].min())&np.isfinite(my)&np.isfinite(mx).all(1)
        def compute(name):
            path=cache/f'{year}-{name}.json'
            if path.is_file():return read(path)
            is_mkt=name in macro
            base=f['market' if is_mkt else 'beat']
            if is_mkt:
                pred,_=market_fit(np.delete(mx,macro.index(name),axis=1),my,mtr,mte)
                metrics=scores(my[mte],pred)
            else:
                fields=[j for j in micro if j!=name]
                pred,_,_=stock_fit(np.delete(x,micro.index(name),axis=1),rel,idx,fields,None)
                metrics=scores(rel[te],pred)
            assert metrics['n']==base['n']
            data=dict(name=name,year=year,n=base['n'],full=base['brier'],without=metrics['brier'],
                      delta=num(metrics['brier']-base['brier']),accuracy=metrics['acc'],fullAcc=base['acc'])
            dump(path,data)
            print(year,name,data['delta'],now(),flush=True)
            return data
        with ThreadPoolExecutor(max_workers=workers) as ex:
            result[str(year)]={item['name']:item for item in ex.map(compute,macro+micro)}
    result['all']={}
    for key in micro+macro:
        a=[v[key] for j,v in result.items() if j!='all']
        w=[row['n'] for row in a]
        result['all'][key]=dict(name=key,year=0,n=sum(w),**{k:num(np.average([row[k] for row in a],weights=w),9) for k in ['full','without','delta','accuracy','fullAcc']})
    pd.DataFrame([it for v in result.values() for it in v.values()]).to_csv(OUT/'ablation.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'ablation.json',dict(created=m['created'],results=result))
    print('剔除实验完成',now(),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,choices=(1,2),default=1)
    run(parser.parse_args().workers)
