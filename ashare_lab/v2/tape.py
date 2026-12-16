"""Immutable point-in-time inputs for the portfolio simulator. No future outcomes here."""
from .common2 import *
from functools import lru_cache

STORE=OUT/'tape'
def prepare():
    STORE.mkdir(parents=True,exist_ok=True)
    m=read(OUT/'models.json')
    with connect(FORECASTS,True) as c:
        dates=c.sql('select tid,trade_date,index_close,prob from market order by tid').df()
        ranks=c.sql('select sid,tid,pos,pup,r5 from rankings order by tid,pos').df()
    off=int(dates.tid.min())
    assert np.all(dates.tid.to_numpy()==np.arange(len(dates))+off)
    with connect(DB,True) as c:
        bars=c.sql(f'select sid,tid,open_px,close_px,adj_close,uncertain from bars where tid>={off}').fetchnumpy()
        uni=c.sql('select sid,market,exchange,delist_date from securities order by sid').df()
    size=(len(dates),len(uni))
    def mat(name):
        a=np.full(size,np.nan,'float64')
        a[bars['tid']-off,bars['sid']]=bars[name]
        return a
    cl,ad,op=mat('close_px'),mat('adj_close'),mat('open_px')
    mult=ad/cl
    marked=pd.DataFrame(ad).ffill().to_numpy()
    prev=np.roll(marked,1,axis=0)
    prev[0]=np.nan
    ref=np.floor(prev/mult*100+.50001)
    cents=np.rint(op*100)
    board=uni.market.to_numpy()
    rates=np.select([board=='北交所',np.isin(board,['科创板','创业板'])],[30,20],10)
    upper=np.floor(ref*(100+rates[None,:])/100+.500001)
    lower=np.floor(ref*(100-rates[None,:])/100+.500001)
    # A conservative proxy for historical main-board ST limits. Today's ST name is never used.
    old=(dates.trade_date.to_numpy('datetime64[D]')<np.datetime64('2026-07-06'))[:,None]&(rates[None,:]==10)
    up=(cents>=upper)|(old&(cents==np.floor(ref*1.05+.500001)))
    down=(cents<=lower)|(old&(cents==np.floor(ref*.95+.500001)))
    bad=(mat('uncertain')==1)|~np.isfinite(ref)
    status=np.where(~np.isfinite(op),3,np.where(bad,4,np.where(up,1,np.where(down,2,0)))).astype('int8')
    # An unresolved action day is not tradable. A known delisting without a quote is written off.
    dead=dates.trade_date.to_numpy('datetime64[D]')[:,None]>=uni.delist_date.to_numpy('datetime64[D]')[None,:]
    status[dead&~np.isfinite(op)]=5
    for k,value in dict(op=op,mult=mult,close=marked,state=status,lot=np.where(board=='科创板',200,100),
                        bench=dates.index_close.to_numpy(),market=dates.prob.to_numpy()).items():
        np.save(STORE/f'{k}.npy',value)
    # Sorted rankings for all simulated signal dates. Sorting depends on predictions only.
    limits=edges(ranks.tid.to_numpy())
    assert len(limits)==len(dates)+1
    assert (np.diff(limits)>=100).all()
    orders={k:[] for k in ('beat','up','momentum')}
    for a,b in zip(limits,limits[1:]):
        rows=ranks.iloc[a:b]
        s=rows.sid.to_numpy()
        orders['beat'].append(s[:100])
        for k,col in [('up','pup'),('momentum','r5')]:
            orders[k].append(s[np.lexsort((s,-rows[col].to_numpy()))[:100]])
    for k,v in orders.items():np.save(STORE/f'{k}.npy',np.asarray(v))
    dump(STORE/'index.json',dict(created=m['created'],date=[d['d'] for d in m['daily']],offset=off))
    print('回测行情已准备',size,now())

class Tape:
    def __init__(self):
        meta=read(STORE/'index.json')
        self.date=meta['date']
        self.offset=meta['offset']
        self.created=meta['created']
        for k in ('op','mult','close','state','lot','bench','market','beat','up','momentum'):
            setattr(self,k,np.load(STORE/f'{k}.npy',mmap_mode='r',allow_pickle=False))

@lru_cache(maxsize=1)
def tape():return Tape()
if __name__=='__main__':prepare()
