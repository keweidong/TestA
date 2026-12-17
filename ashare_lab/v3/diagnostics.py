"""Evaluation only. No simulator or live rank lookup imports any outcome arrays."""
from .finance import DB3
from .signals import signals
from .settings import *
from scipy.stats import rankdata

def test_day(x,y):
    # Equal fractional membership where a quintile boundary crosses a tie.
    sel=np.isfinite(x)&np.isfinite(y)
    x,y=x[sel],y[sel]
    if len(x)<50:return [len(x),np.nan,np.nan]
    k=len(x)//5
    rx=rankdata(x);ry=rankdata(y)
    def tail(sign):
        z=sign*x
        cutoff=np.partition(z,k-1)[k-1]
        lo=z<cutoff
        return (y[lo].sum()+(k-lo.sum())*y[z==cutoff].mean())/k
    return [len(x),float(corr(rx,ry)),tail(-1)-tail(1)]

def analyse():
    t=tape();a=signals()
    report=read(OUT/'finance.json')
    with connect(DB3,True) as con:
        raw=con.sql('select '+','.join(FLD)+' from reports order by rid').df().to_numpy(float)
    with connect(FORECASTS,True) as con:
        rows=con.sql('select sid,tid,return5 from rankings where return5 is not null').fetchnumpy()
    y=np.full(a.pos.shape,np.nan)
    y[rows['tid']-t.offset,rows['sid']]=rows['return5']
    ix=np.flatnonzero(np.isfinite(y).any(axis=1))
    results=[]
    for i in ix:
        live=a.cov[i] & np.isfinite(y[i])
        values=raw[a.rid[i,live]]
        x=np.column_stack((values,a.quality[i,live]))
        stats=[test_day(column,y[i,live]) for column in x.T]
        results.append(stats)
    days=np.asarray(t.date)[ix]
    year=np.array([d[:4] for d in days])
    r=np.array(results)
    out={};flat=[]
    for k in ['all',*np.unique(year)]:
        mask=np.ones(len(ix),bool) if k=='all' else year==k
        items=[]
        for j,feature in enumerate(FLD+['quality']):
            n,ic,spread=r[mask,j].T
            item=dict(key=feature,n=int(n.sum()),ic=num(np.nanmean(ic)),rate=num(np.nanmean(ic>0)),
                      spread=num(np.nanmean(spread)),days=int(np.isfinite(ic).sum()))
            items.append(item);flat.append(dict(year=k,**item))
        out[k]=items
    pd.DataFrame(flat).to_csv(OUT/'factor_scores.csv',encoding='utf-8-sig',index=False)
    dump(OUT/'diagnostics.json',dict(data=report['created'],periods=out))
    print(out['all'])
if __name__=='__main__':analyse()
