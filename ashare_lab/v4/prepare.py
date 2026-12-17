"""Join disjoint raw calendars without stitching across a missing price. Build feature shards."""
from .settings import *
from .backfill import CACHE,codes
from ingest import load_panel
from factors import compute
from v2.models import rank_panel
import gc,contextlib,io

def limits(board,dates,opening,reference):
    # Four ordinary board regimes. For the old main board a 5% price is also treated as locked.
    star=board=='科创板';chinext=board=='创业板';north=board=='北交所'
    rate=np.where(north[None,:],30,np.where(star[None,:]|(chinext[None,:]&(dates[:,None]>=np.datetime64('2020-08-24'))),20,10))
    old=(dates[:,None]<np.datetime64('2026-07-06'))&(board[None,:]=='主板')
    upper=np.floor(reference*(100+rate)/100+.500001)
    lower=np.floor(reference*(100-rate)/100+.500001)
    up=(opening>=upper)|(old&(opening==np.floor(reference*1.05+.500001)))
    down=(opening<=lower)|(old&(opening==np.floor(reference*.95+.500001)))
    return np.where(up,1,np.where(down,2,0))

def market_data(a,uni,cal,folder=TAPE,first=FIRST):
    days=cal.trade_date.to_numpy('datetime64[D]')
    off=int(np.searchsorted(days,np.datetime64(first)))
    board=uni.market.to_numpy()
    n=len(uni)
    folder.mkdir(exist_ok=True,parents=True)
    # Store the unit conversions only for executed days. Forward filling is for
    # valuation during a gap, never for trade prices or model signals.
    total=len(days)-off
    raw_close=pd.DataFrame(a['adj_close'].T).ffill().to_numpy()
    write_array(folder,'close',raw_close[off:])
    write_array(folder,'op',a['open_px'][:,off:].T)
    write_array(folder,'lot',np.where(board=='科创板',200,100))
    ratios=np.lib.format.open_memmap(folder/'mult.npy',mode='w+',dtype='float64',shape=(total,n))
    states=np.zeros((total,n),'int8')
    for start in range(off,len(days),160):
        sl=slice(start,start+160);piece=slice(start-off,start-off+160)
        raw=a['close_px'][:,sl].T.astype('float64')
        ad=a['adj_close'][:,sl].T.astype('float64')
        mult=ad/raw
        ratios[piece]=mult
        op=a['open_px'][:,sl].T.astype('float64')
        prev=raw_close[start-1:start-1+len(raw)]
        ref=np.floor(prev/mult*100+.50001)
        limit=limits(board,days[sl],np.rint(op*100),ref)
        bad=a['uncertain'][:,sl].T|~np.isfinite(ref)
        dead=days[sl,None]>=uni.delist_date.to_numpy('datetime64[D]')[None,:]
        states[piece]=np.where(~np.isfinite(op),np.where(dead,5,3),np.where(bad,4,limit))
    ratios.flush()
    write_array(folder,'state',states)
    price=cal.index_close.astype(float)
    idx=pd.DataFrame(dict(close=price,trend=price.pct_change(PLAN['trendDays']),vol=price.pct_change().rolling(PLAN['volDays']).std()*np.sqrt(PLAN['annual'])))
    assert not idx.iloc[off:].isna().any().any()
    write_array(folder,'index',idx.iloc[off:].to_numpy())
    return off

def slice_period(a,uni,cal,idx):
    lo=max(0,int(idx[0])-125);hi=min(len(cal),int(idx[-1])+6)
    data={k:arr[:,lo:hi] for k,arr in a.items()}
    with contextlib.redirect_stdout(io.StringIO()):
        features,labels,meta=compute(uni,cal.iloc[lo:hi],data)
    fields=[x['feature'] for x in meta if x['module']!='market']
    pool=np.isfinite(features['r20'])
    for key in fields:pool &= np.isfinite(features[key])
    pool[:,:idx[0]-lo]=False;pool[:,idx[-1]-lo+1:]=False
    t,s=np.nonzero(pool.T)
    x=np.column_stack([features[col][s,t] for col in fields])
    ret=labels['return5'][s,t]
    tid=(t+lo).astype('int32')
    assert np.array_equal(np.unique(tid),idx)
    y=rank_panel(x,tid,ret)
    return fields,dict(x=x,y=y,tid=tid,sid=s.astype('int32'))

def prepare():
    lock()
    missing=[c for c in codes() if not (CACHE/f'{c}.json.gz').exists()]
    if missing:raise RuntimeError('早期缓存尚不完整 '+str(missing[:5]))
    print('读取扩展日历',now(),flush=True)
    uni,cal,a,actions,issues,gaps=load_panel(RAW/BASE_DATE,prior=(CACHE,))
    days=cal.trade_date.to_numpy('datetime64[D]')
    assert str(days[-1])==BASE_DATE and len(days)==4000
    off=market_data(a,uni,cal)
    stocks=uni[['symbol','name','exchange','market','industry']].fillna('').values.tolist()
    price=a['close_px']
    report=dict(fromDay=str(days[0]),end=str(days[-1]),calendar=len(days),offset=off,marketStart=str(days[off]),
       symbols=len(uni),retired=int(uni.list_status.eq('D').sum()),rawBars=int(np.isfinite(price).sum()),
       earlyBars=int(np.isfinite(price[:,:2000]).sum()),earlyN=int(np.isfinite(price[:,:2000]).any(1).sum()),
       noBars=gaps,issues=len(issues),uncertain=int(a['uncertain'].sum()),byYear=[])
    dump(TAPE/'metadata.json',dict(days=[str(d) for d in days],stocks=stocks,offset=off))
    print('日线汇总',report,flush=True)
    y0=cal.trade_date.dt.year.to_numpy()
    for year in range(2011,int(y0[-1])+1):
        idx=np.flatnonzero(y0==year)
        fields,rows=slice_period(a,uni,cal,idx)
        assert len(fields)==20
        for k,x in rows.items():write_array(HISTORY/str(year),k,x)
        report['byYear'].append(dict(year=year,n=len(rows['tid']),days=len(idx),known=int(np.isfinite(rows['y']).sum())))
        print(year,len(rows['tid']),now(),flush=True)
        del rows
        gc.collect()
    report.update(fields=fields,created=now())
    dump(OUT/'universe.json',report)
    print('行情准备结束',now(),flush=True)
if __name__=='__main__':prepare()
