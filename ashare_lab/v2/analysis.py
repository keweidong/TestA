"""Cross-sectional diagnostics for stock features, time-series diagnostics for market features."""
from .common2 import *
from scipy.stats import rankdata
import warnings

def matrix(ranked):
    z=ranked-ranked.mean(axis=0)
    scale=np.sqrt((z*z).sum(axis=0))
    z/=np.where(scale>0,scale,np.nan)
    return z.T@z

def calc(x,y,groups=True):
    rank=rankdata(x,axis=0)
    q=np.array([by_quintile(a,y) for a in x.T]) if groups else None
    return corr(x,y),corr(rank,rankdata(y)),matrix(rank),q

def fmt(seq):
    return [num(u,6) for u in seq]

def compute():
    m=read(OUT/'models.json')
    names,macro=m['stockFields'],m['marketFields']
    with connect(FORECASTS,True) as c:
        mkt=c.sql('select * from market where fwd is not null order by tid').df()
    start=int(mkt.tid.iloc[0])
    with connect(DB,True) as c:
        a=c.sql("select sid,tid,"+','.join(names)+f" from factors where tid>={start}").fetchnumpy()
        r=c.sql(f"select sid,tid,return5 from outcomes where tid>={start}").fetchnumpy()
    targets=np.full((len(m['daily']),len(m['stocks'])),np.nan,dtype='float32')
    targets[r['tid']-start,r['sid']]=np.ma.filled(r['return5'],np.nan)
    y=targets[a['tid']-start,a['sid']]
    del r,targets
    x=np.column_stack([np.ma.filled(a.pop(k),np.nan) for k in names])
    valid=np.isfinite(y)&np.isfinite(x).all(1)
    take=np.flatnonzero(valid)
    take=take[np.argsort(a['tid'][take],kind='stable')]
    t=a['tid'][take]
    del a
    ix=edges(t)
    assert np.array_equal(t[ix[:-1]],mkt.tid.to_numpy())
    assert np.array_equal(np.diff(ix),[d['valid'] for d in m['daily'] if d['valid']])
    stats=[]
    for j,(lo,hi) in enumerate(zip(ix,ix[1:])):
        sel=take[lo:hi]
        if j%200==0:print('截面分析',j,len(ix)-1,now(),flush=True)
        stats.append(calc(x[sel].astype('float64'),y[sel].astype('float64')))
    del x,y,take
    ic,rc,cc,q=[np.stack(a) for a in zip(*stats)]
    dates=mkt.trade_date.dt.strftime('%Y-%m-%d').to_numpy()
    months=np.asarray([d[:7] for d in dates])
    years=np.asarray([d[:4] for d in dates])
    mx=mkt[macro].to_numpy('float64')
    my=mkt.fwd.to_numpy()
    def block(ind):
        a,b,c,d=calc(mx[ind],my[ind])
        record={}
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            for j,k in enumerate(names):
                x=rc[ind,j]
                live=x[np.isfinite(x)]
                sd=live.std(ddof=1)
                record[k]=dict(ic=num(np.nanmean(ic[ind,j])),rank=num(np.nanmean(x)),n=len(live),
                    positive=num((live>0).mean()),ir=num(live.mean()/sd if sd>0 else np.nan),
                    groups=fmt(q[ind,j].mean(0)))
            for j,k in enumerate(macro):
                record[k]=dict(ic=num(a[j]),rank=num(b[j]),n=len(ind),positive=None,ir=None,groups=fmt(d[j]))
            stock=np.nanmean(cc[ind],0)
        return dict(metrics=record,stock=[fmt(r) for r in stock],market=[fmt(r) for r in c])
    allinds=np.arange(len(dates))
    periods={'all':block(allinds),**{yr:block(allinds[years==yr]) for yr in np.unique(years)}}
    rolling=[]
    def roll(end):
        ind=allinds[end-60:end]
        ri=corr(rankdata(mx[ind],axis=0),rankdata(my[ind]))
        return dict(zip(names+macro,fmt(np.r_[np.nanmean(rc[ind],axis=0),ri])))
    for month in np.unique(months):
        j=np.flatnonzero(months==month)[-1]+1
        if j>=60:rolling.append([dates[j-1],roll(j)])
    dump(OUT/'effect.json',dict(created=m['created'],periods=periods,rolling=rolling,previous=roll(len(dates)-60),
                                  recent=roll(len(dates)),first=dates[0],last=dates[-1]))
    pd.DataFrame([dict(period=k,factor=name,**{kk:vv for kk,vv in v.items() if kk!='groups'},
                            **{f'q{i+1}':u for i,u in enumerate(v['groups'])})
            for k,period in periods.items() for name,v in period['metrics'].items()]).to_csv(OUT/'effect.csv',index=False,encoding='utf-8-sig')
    df=pd.DataFrame(rc,index=dates,columns=names)
    df.to_csv(OUT/'daily_rank_ic.csv',index_label='signal_date',encoding='utf-8-sig',float_format='%.7f')
    print('分析完成',now(),flush=True)
if __name__=='__main__':compute()
