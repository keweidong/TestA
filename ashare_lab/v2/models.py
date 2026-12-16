"""Train two distinct tasks, sharing dates only. Outcomes never enter daily ranks."""
from .common2 import *
from train import fit,sigmoid,calibrator,apply_cal
from scipy.stats import rankdata
import gc

def panel():
    with connect(DB,True) as db:
        meta=db.sql('select * from factor_catalog').df()
        dates=db.sql('select * from calendar order by tid').df()
        stocks=db.sql("select sid,symbol,name,exchange,market,coalesce(nullif(industry,''),'未分类') as industry from securities order by sid").df()
        micro=meta.loc[meta.module!='market','feature'].tolist()
        macro=meta.loc[meta.module=='market','feature'].tolist()
        # Market columns are constant across securities for a given session.
        mx=db.sql('select tid,'+','.join('min('+n+') as '+n for n in macro)+' from factors group by tid order by tid').df()
        dates=dates.merge(mx,how='left',on='tid',validate='one_to_one')
        k=len(dates)
        obj=db.sql('select sid,tid,return5 from outcomes').fetchnumpy()
        ret=np.full((k,len(stocks)),np.nan,'float32')
        ret[obj['tid'],obj['sid']]=np.ma.filled(obj['return5'],np.nan)
        del obj
        cols=db.sql('select sid,tid,'+','.join(micro)+' from factors').fetchnumpy()
    sid,t=cols.pop('sid'),cols.pop('tid')
    take=np.lexsort((sid,t))
    x=np.empty((len(t),len(micro)),'float32')
    for j,name in enumerate(micro):
        x[:,j]=np.ma.filled(cols.pop(name),np.nan)[take]
    good=np.isfinite(x).all(1)
    if not good.all():
        x=x[good];take=take[good]
    sid,t=sid[take],t[take]
    assert len(x)>0 and np.all(np.diff(t.astype('int64')*len(stocks)+sid)>0)
    y=ret[t,sid]
    dates['fwd']=dates.index_close.shift(-PERIOD)/dates.index_close-1
    return meta,dates,stocks,micro,macro,x,t,sid,y

def rank_panel(x,t,ret):
    rel=np.full_like(ret,np.nan)
    bounds=edges(t)
    for a,b in zip(bounds,bounds[1:]):
        # No masks involving t+5 may be applied to this feature transformation.
        x[a:b]=(rankdata(x[a:b],axis=0,method='average')-.5)/(b-a)
        r=ret[a:b]
        known=np.isfinite(r)
        if known.sum()>=10:
            rel[a:b][known]=(r[known]>np.median(r[known]))
    return rel

def market_fit(x,y,tr,test):
    mu=x[tr].mean(0);sd=x[tr].std(0)
    sd[sd<1e-10]=1
    xv=np.clip((x-mu)/sd,-5,5)
    w=fit(xv[tr],y[tr],.2)
    return sigmoid(w[0]+xv[test]@w[1:]),dict(mean=mu.tolist(),std=sd.tolist(),coef=w.tolist())

def stock_fit(x,y,idx,names,filename):
    import lightgbm as lgb
    tr,ca,te=idx
    params=dict(objective='binary',learning_rate=.065,num_leaves=15,min_data_in_leaf=1400,
                lambda_l2=12.,feature_fraction=.9,max_bin=63,num_threads=5,seed=8517,
                force_col_wise=True,deterministic=True,verbosity=-1)
    ds=lgb.Dataset(x[tr],label=y[tr],feature_name=names)
    m=lgb.train(params,ds,num_boost_round=64)
    del ds
    def raw(mask):
        return m.predict(x[mask],raw_score=True,num_threads=5)
    ab=calibrator(raw(ca),y[ca])
    z=raw(te)
    p=apply_cal(z,ab)
    imp=m.feature_importance(importance_type='gain')
    if filename is not None:m.save_model(str(filename))
    return p.astype('float32'),z.astype('float32'),dict(cal=ab,gain=(imp/max(1.,imp.sum())).tolist(),params=params)

def scores(y,p):
    mask=np.isfinite(y)&np.isfinite(p)
    if not mask.any():return None
    a=y[mask].astype('float64');b=p[mask].astype('float64')
    return dict(n=len(a),rate=num(a.mean()),p=num(b.mean()),acc=num(np.mean((b>.5)==a)),brier=num(np.mean((a-b)**2)),
                logloss=num(-np.mean(a*np.log(b.clip(1e-12,1))+(1-a)*np.log((1-b).clip(1e-12,1)))),
                calls=num((b>.5).mean()))

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    print('读取全市场面板',now(),flush=True)
    meta,cal,stocks,micro,macro,x,t,sid,r=panel()
    day=cal.trade_date.to_numpy('datetime64[D]')
    feat=pd.DataFrame({'sid':sid,'tid':t,'r5':x[:,micro.index('r5')].copy(),'vol20':x[:,micro.index('vol20')].copy()})
    print(len(x),'按日转换因子分位',now(),flush=True)
    rel=rank_panel(x,t,r)
    up=np.where(np.isfinite(r),r>0,np.nan).astype('float32')
    years=range(FIRST_YEAR,cal.trade_date.dt.year.max()+1)
    mi=cal.tid.to_numpy()
    mfeatures=cal[macro].to_numpy('float64')
    my=np.where(cal.fwd.notna(),cal.fwd>0,np.nan)
    cal['prob']=np.nan
    folds=[];daily=[];allrows=[]
    tmp=OUT/'forecasts.next.duckdb'
    out=connect(tmp)
    try:
        for year in years:
            tr,ca,te=partition(t,year,day,np.isfinite(rel))
            if not te.any():continue
            mtr,mca,mte=partition(mi,year,day,np.isfinite(my)&np.isfinite(mfeatures).all(1))
            # Daily market logit uses every available mature date, through the previous December.
            train_m=(mi+PERIOD<mi[mte].min())&np.isfinite(my)&np.isfinite(mfeatures).all(1)
            assert t[tr].max()+PERIOD<t[ca].min() and t[ca].max()+PERIOD<t[te].min()
            assert mi[train_m].max()+PERIOD<mi[mte].min()
            mp,minfo=market_fit(mfeatures,my,train_m,mte)
            cal.loc[mte,'prob']=mp
            print(year,'大盘',int(train_m.sum()),'个股',int(tr.sum()),int(ca.sum()),int(te.sum()),now(),flush=True)
            beat,z,bi=stock_fit(x,rel,(tr,ca,te),micro,OUT/f'beat-{year}.txt')
            pred,_,pi=stock_fit(x,up,(tr,ca,te),micro,OUT/f'up-{year}.txt')
            if not np.isfinite(beat+pred).all() or bi['cal'][1]<=0:raise ValueError('相对模型校准失败')
            local=feat.loc[te].reset_index(drop=True)
            tv=t[te];rv=r[te];uv=up[te];bv=rel[te]
            rk=np.empty(len(tv),'int32')
            bounds=edges(tv)
            for a,b in zip(bounds,bounds[1:]):
                j=tv[a]
                ix=np.argsort(-z[a:b],kind='stable')
                rk[a:b][ix]=np.arange(1,b-a+1)
                valid=np.isfinite(rv[a:b])
                nt=int(valid.sum())
                gs=None
                if nt>=10:
                    vs=np.stack([rv[a:b][valid],uv[a:b][valid]],axis=1)
                    gs=by_quintile(z[a:b][valid],vs).round(7).tolist()
                daily.append(dict(d=str(day[j]),ix=num(cal.index_close[j],2),p=num(cal.prob[j]),r=num(cal.fwd[j]),
                                   width=num(cal.breadth[j]),n=int(b-a),valid=nt,groups=gs))
            local['pos']=rk;local['pbeat']=beat;local['pup']=pred
            local['return5']=rv;local['beat']=bv
            local=local.sort_values(['tid','pos'])
            add_table(out,'rankings',local,len(folds)>0)
            record=dict(year=year,tr=int(tr.sum()),ca=int(ca.sum()),te=int(te.sum()),marketN=int(train_m.sum()),
                        trainEnd=str(day[t[tr].max()+PERIOD]),calStart=str(day[t[ca].min()]),calEnd=str(day[t[ca].max()+PERIOD]),
                        marketEnd=str(day[mi[train_m].max()+PERIOD]),first=str(day[tv[0]]),end=str(day[tv[-1]]),
                        market=scores(my[mte],mp),up=scores(uv,pred),beat=scores(bv,beat),
                        stockGain=bi['gain'],upGain=pi['gain'],marketCoef=minfo['coef'][1:])
            folds.append(record)
            dump(OUT/f'fit-{year}.json',dict(fold=record,marketFields=macro,stockFields=micro,
                            market=minfo,beat=bi,up=pi))
            allrows.append(np.column_stack([uv,pred,bv,beat]))
            print(year,'完成',record['beat'],record['up'],now(),flush=True)
            del local;gc.collect()
        add_table(out,'market',cal.loc[cal.prob.notna()].copy())
        add_table(out,'universe',stocks)
        out.execute('checkpoint')
    finally:out.close()
    tmp.replace(FORECASTS)
    uv,pred,bv,beat=np.concatenate(allrows).T
    overall=dict(market=scores(my,cal.prob.to_numpy()),up=scores(uv,pred),beat=scores(bv,beat))
    dump(OUT/'models.json',dict(folds=folds,daily=daily,meta=meta.to_dict('records'),stockFields=micro,
        marketFields=macro,overall=overall,stocks=stocks.values.tolist(),created=now()))
    pd.DataFrame([{**{k:f[k] for k in ['year','tr','ca','te','marketN','trainEnd','calEnd','first','end']},'task':task,**f[task]}
              for f in folds for task in ['market','beat','up']]).to_csv(OUT/'model_scores.csv',encoding='utf-8-sig',index=False)
    print('模型汇总',overall,now(),flush=True)

if __name__=='__main__':build()
