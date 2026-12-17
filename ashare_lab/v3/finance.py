"""As-of financial factors. A data-vendor snapshot is not an original filing archive."""
from .settings import *
from .fetch import dates,read_period,CACHE
from scipy.stats import rankdata
import hashlib

DB3=OUT/'financial.duckdb'
FORMULAS=['加权 ROE × 4 / 季度序号','累计营业总收入同比增长率','归母净利润同比增长率',
          '归母净利润 / 营业总收入','每股经营现金流 / 每股净资产 × 4 / 季度序号','销售毛利率']

def clean(uni,calendar):
    df=pd.DataFrame([a for d in dates() for a in read_period(d)])
    raw=len(df)
    df=df.rename(columns={'SECUCODE':'symbol','REPORTDATE':'period','NOTICE_DATE':'notice','UPDATE_DATE':'revised','EITIME':'entered'})
    df=df.merge(uni[['sid','symbol']],on='symbol',how='inner',validate='many_to_one')
    assert not df.duplicated(['sid','period']).any()
    times=['period','notice','revised','entered']
    for c in times:df[c]=pd.to_datetime(df[c],errors='coerce').dt.normalize()
    df['cutoff']=df[times].max(axis=1,skipna=False)
    matched=len(df)
    df=df.loc[df.cutoff.notna()&(df.period<=df.notice)].copy()
    effective=np.searchsorted(calendar,df.cutoff.to_numpy('datetime64[D]'),side='right')
    df['effective']=np.r_[calendar,np.datetime64('NaT','D')][effective]
    q=df.period.dt.quarter
    # Provider supplies cumulative percentage values. All factors are stored as ratios.
    df['roe']=df.WEIGHTAVG_ROE*.01*4/q
    df['sales_yoy']=df.YSTZ*.01
    df['profit_yoy']=df.SJLTZ*.01
    df['margin']=df.PARENT_NETPROFIT/df.TOTAL_OPERATE_INCOME.where(df.TOTAL_OPERATE_INCOME>0)
    df['cash_equity']=df.MGJYXJJE/df.BPS.where(df.BPS>0)*4/q
    df['gross']=df.XSMLL*.01
    df[FLD]=df[FLD].replace([np.inf,-np.inf],np.nan)
    df=df.sort_values(['period','sid']).reset_index(drop=True)
    df['rid']=np.arange(len(df),dtype='int32')
    info=dict(raw=raw,matched=matched,valid=len(df),available=int(df.effective.notna().sum()),
              updated=int((df.revised>df.notice).sum()),sourceSymbols=int(df.symbol.nunique()),periods=len(dates()),
              first=dates()[-1],last=dates()[0],lag=int((df.cutoff-df.period).dt.days.median()))
    return df,info

def map_rows(df,days,n):
    # Row IDs grow with reporting period. Ignore a late update to an older period if
    # a newer report is already observable. Missing or expired rows stay neutral.
    order=np.full((len(days),n),-1,'int32')
    live=df.loc[df.effective.notna()&(df.effective<=pd.Timestamp(days[-1]))]
    offset=np.searchsorted(days,live.effective.to_numpy('datetime64[D]'))
    np.maximum.at(order,(offset,live.sid.to_numpy()),live.rid.to_numpy())
    np.maximum.accumulate(order,axis=0,out=order)
    age=(days[:,None]-df.period.to_numpy('datetime64[D]')[order]).astype('int32')
    order[(age<0)|(age>AGE_LIMIT)]=-1
    return order

def score_day(raw):
    ranks=rankdata(raw,axis=0,nan_policy='omit')
    count=np.isfinite(raw).sum(0)
    ranks=(ranks-.5)/np.maximum(1,count)
    ok=np.isfinite(raw).sum(1)>=3
    score=np.nan_to_num(ranks,nan=.5).mean(1)
    score[~ok]=.5
    return score,ok

def prepare():
    OUT.mkdir(exist_ok=True,parents=True)
    t=tape()
    with connect(DB,True) as src:
        uni=src.sql('select sid,symbol,exchange from securities order by sid').df()
        cal=src.sql('select tid,trade_date,index_close from calendar order by tid').df()
    calendar=cal.trade_date.to_numpy('datetime64[D]')
    days=np.asarray(t.date,'datetime64[D]')
    assert np.array_equal(days,calendar[t.offset:])
    data,info=clean(uni,calendar)
    print('财报清洗',info,flush=True)
    selected=map_rows(data,days,len(uni))
    values=data[FLD].to_numpy('float64')
    with connect(FORECASTS,True) as m:
        src=m.sql('select tid,sid,pos,vol20,pbeat from rankings order by tid,pos').fetchnumpy()
    shape=t.close.shape
    pos=np.zeros(shape,'int16')
    vol=np.full(shape,np.nan,'float32')
    beat=vol.copy()
    idx=src['tid']-t.offset,src['sid']
    pos[idx]=src['pos'];vol[idx]=src['vol20'];beat[idx]=src['pbeat']
    selected[pos==0]=-1
    score=np.full(shape,.5,'float32')
    cov=np.zeros(shape,'bool')
    coverage=[]
    for i,d in enumerate(t.date):
        active=pos[i]>0
        s=selected[i,active]
        raw=values[s].copy()
        raw[s<0]=np.nan
        score[i,active],cov[i,active]=score_day(raw)
        good=selected[i,cov[i]]
        ages=(days[i]-data.period.to_numpy('datetime64[D]')[good]).astype('int64')
        coverage.append([d,int(active.sum()),int(len(good)),int(np.median(ages)) if len(ages) else None])
    assert np.isfinite(score).all()
    price=cal.index_close
    ma=price.rolling(60).mean()
    rv=price.pct_change().rolling(20).std()*np.sqrt(242)
    indicator=np.column_stack((price,ma,rv))[t.offset:]
    assert np.isfinite(indicator).all()
    frame=pd.DataFrame(coverage,columns=['day','eligible','covered','median_age'])
    info.update(created=now(),source=t.created,ageLimit=AGE_LIMIT,n=int(frame.eligible.sum()),
                live=int(cov.sum()),lastDay=coverage[-1],byYear=[],byVenue=[],coverage=coverage,fields=FLD,names=NAMES,formulas=FORMULAS)
    for year,g in frame.groupby(frame.day.str[:4]):
        info['byYear'].append([year,int(g.covered.sum()),int(g.eligible.sum()),int(g.median_age.median())])
    for ex in ['SH','SZ','BJ']:
        on=uni.exchange.to_numpy()==ex
        info['byVenue'].append([ex,int(cov[-1,on].sum()),int((pos[-1,on]>0).sum())])
    for key,x in dict(pos=pos,vol=vol,beat=beat,rid=selected,quality=score,cov=cov,index=indicator).items():
        np.save(OUT/(key+'.npy'),x)
    tmp=OUT/'financial.next.duckdb'
    with connect(tmp) as con:
        add_table(con,'reports',data)
        add_table(con,'catalog',pd.DataFrame(dict(feature=FLD,title=NAMES,formula=FORMULAS)))
        add_table(con,'coverage',frame)
        for k in range(0,len(days),100):
            i,s=np.where(pos[k:k+100]>0);i+=k
            q=selected[i,s]
            x=pd.DataFrame(dict(sid=s.astype('int32'),tid=(i+t.offset).astype('int32'),trade_date=days[i],
                    rid=pd.array(np.where(q>=0,q,np.nan),dtype='Int32'),base_rank=pos[i,s],quality=score[i,s],usable=cov[i,s]))
            add_table(con,'daily',x,k>0)
        con.execute('create or replace view factors as select d.*,r.period,r.notice,r.revised,r.entered,r.cutoff,r.effective,'+
                    ','.join('r.'+k for k in FLD)+' from daily d left join reports r using(rid,sid)')
        con.execute('checkpoint')
    tmp.replace(DB3)
    frame.to_csv(OUT/'coverage.csv',index=False,encoding='utf-8-sig')
    fp=[dict(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in sorted(CACHE.glob('*.json.gz'))]
    dump(OUT/'sources.json',fp)
    dump(OUT/'finance.json',info)
    print('有效覆盖',info['live'],info['n'],info['byYear'],info['lastDay'],info['byVenue'],flush=True)
if __name__=='__main__':prepare()
