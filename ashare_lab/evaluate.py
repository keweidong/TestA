"""Paired evaluation; resample entire trading days, never individual securities."""
from common import *
from train import MODELS
import csv, argparse
TITLES=['个股历史上涨率','单股 · 5 因子','联合 · 5 因子','联合 · 扩展因子','联合 · LightGBM']
EDGES=np.array([0,.35,.4,.45,.475,.5,.525,.55,.60,.65,1.000001])
def counts(idx,w,n):
    return np.bincount(idx,weights=w,minlength=n)
def roundlist(x,d=6):
    return np.asarray(x,dtype=float).round(d).tolist()
def blocks(daily):
    # daily: T × (1 + Models * 3) for n, hits, squared error, log loss
    n=len(daily)
    if n<60:return [None]*len(MODELS)
    rng=np.random.default_rng(243)
    k=20
    starts=rng.integers(0,n,size=(2000,(n-1)//k+1))
    ids=((starts[:,:,None]+np.arange(k))%n).reshape(len(starts),-1)[:,:n]
    # Bootstrap counts conserve the cross-section and pairing, including repeated dates.
    W=np.zeros((len(ids),n),dtype='float32')
    np.add.at(W,(np.arange(len(ids))[:,None],ids),1)
    b=W@daily
    intervals=[]
    for i in range(len(MODELS)):
        intervals.append([roundlist(np.quantile((b[:,1+3*i+j]-b[:,4+j])/b[:,0],[.025,.975]),7) for j in (0,1)])
    return intervals
def summarize(pred,cal,uni):
    nstocks=len(uni)
    T=len(cal)
    ds=cal.trade_date.dt.strftime('%Y-%m-%d').tolist()
    mo=cal.trade_date.dt.strftime('%Y-%m').to_numpy()
    year=cal.trade_date.dt.year.to_numpy()
    ids=pred['sid'].to_numpy()
    t=pred.tid.to_numpy()
    y=pred.up5.to_numpy()
    valid=np.isfinite(y)
    paired=valid&pred.single.notna().to_numpy()
    n=counts(ids[paired],None,nstocks)
    real=counts(ids[paired],y[paired],nstocks)
    last=np.full(nstocks,-1)
    np.maximum.at(last,ids,t)
    # Fixed-day aggregation, one row of losses per venue,date,model.
    venues=['SH','SZ','BJ']
    v=pd.Categorical(uni.exchange,categories=venues).codes.astype('int32')[ids]
    assert (v>=0).all()
    pos=v*T+t
    size=T*3
    agg=np.zeros((size,2+len(MODELS)*3))
    agg[:,0]=counts(pos[paired],None,size)
    agg[:,1]=counts(pos[paired],y[paired],size)
    bins=[]
    calls=[]
    firms=[]
    last_rows=pred.loc[t==last[ids]].set_index('sid').reindex(range(nstocks))
    all_scores=[]
    for j,m in enumerate(MODELS):
        p=pred[m].to_numpy(dtype='float64')
        y0=y[paired]
        pp=p[paired]
        hit=(pp>.5)==y0
        calls.append(counts(pos[paired],pp>.5,size).reshape(3,T))
        bs=(pp-y0)**2
        q=np.clip(pp,1e-10,1-1e-10)
        loss=-(y0*np.log(q)+(1-y0)*np.log1p(-q))
        for h,z in enumerate((hit,bs,loss)):agg[:,2+j*3+h]=counts(pos[paired],z,size)
        firms.append((counts(ids[paired],hit,nstocks),counts(ids[paired],bs,nstocks)))
        bi=np.searchsorted(EDGES[1:],pp,side='right')
        N=len(EDGES)-1
        flat=(pos[paired]*N+bi)
        b=np.stack([counts(flat,w,size*N).reshape(3,T,N) for w in (None,pp,y0)],axis=3)
        bins.append(b)
        use=valid&np.isfinite(p)
        all_scores.append(dict(model=m,n=int(use.sum()),acc=float(np.mean((p[use]>.5)==y[use])),
                         brier=float(np.mean((p[use]-y[use])**2))))
    daily=agg.reshape(3,T,-1)
    L=[];sector=np.array(uni.industry.replace('', '未分类').fillna('未分类'))
    for i,row in enumerate(uni.itertuples()):
        r=last_rows.iloc[i]
        L.append([row.symbol,row.name,row.market,sector[i],row.list_status,int(row.bar_count),
                  int(n[i]),int(real[i]),ds[last[i]] if last[i]>=0 else '',
                  *[round(float(r[m]),6) if np.isfinite(r[m]) else None for m in MODELS],
                  *[[int(h[i]),round(float(b[i]),6)] for h,b in firms]])
    result={}
    for j,ex in enumerate(['ALL']+venues):
        daily_v=daily.sum(0) if not j else daily[j-1]
        b=[x.sum(0) if not j else x[j-1] for x in bins]
        pred_up=[x.sum(0) if not j else x[j-1] for x in calls]
        for yy in [0,*sorted(set(year[t].tolist()))]:
            dates=(daily_v[:,0]>0)&((year==yy) if yy else True)
            if not dates.any():continue
            g=daily_v[dates];total=g.sum(0)
            ci=blocks(np.delete(g,1,axis=1))
            z=dict(n=int(total[0]),up=int(total[1]),dates=len(g),first=ds[np.where(dates)[0][0]],
                   end=ds[np.where(dates)[0][-1]],models=[],months=[])
            for i,m in enumerate(MODELS):
                sc=total[2+3*i:5+3*i]/total[0]
                kb=b[i][dates].sum(0)
                positives=pred_up[i][dates].sum()
                tp=(total[2+3*i]+positives+total[1]-total[0])/2
                tn=total[2+3*i]-tp
                tpr=tp/max(total[1],1)
                tnr=tn/max(total[0]-total[1],1)
                z['models'].append(dict(acc=round(sc[0],8),bs=round(sc[1],8),loss=round(sc[2],8),
                                        positive_rate=round(positives/total[0],8),balanced=round((tpr+tnr)/2,8),
                                        tpr=round(tpr,8),tnr=round(tnr,8),
                                        ci=ci[i],bins=[[a,int(u),round(w/u,6),round(f/u,6)] for a,(u,w,f) in enumerate(kb) if u>0]))
            for month in sorted(set(mo[dates])):
                g0=daily_v[dates&(mo==month)].sum(0)
                z['months'].append([month,int(g0[0]),*roundlist(g0[2:]/g0[0],7)])
            result[f'{ex}_{yy}']=z
    return result,L,all_scores

def readjson(file):return json.loads(file.read_text(encoding='utf8'))
def evaluate(dbpath,folder,sample=False):
    model=connect(folder/'results.duckdb',True)
    pred=model.sql('select * from predictions').df()
    model.close()
    db=connect(dbpath,True)
    uni=db.sql('select * from securities order by sid').df()
    cal=db.sql('select * from calendar order by tid').df()
    meta=db.sql('select * from factor_catalog').df()
    assert np.array_equal(uni.sid,np.arange(len(uni)))
    groups=db.sql("""select exchange,market,count(*) as target_n,sum(case when bar_count>0 then 1 else 0 end) ingested,
              sum(case when list_status='D' and bar_count>0 then 1 else 0 end) retired,
              sum(bar_count) n from securities group by 1,2 order by 1 desc,2""").df()
    group_rows=groups.to_dict('records')
    count_factors=int(db.sql('select count(*) from factors').fetchone()[0])
    db.close()
    overall,stocks,all_scores=summarize(pred,cal,uni)
    settings=readjson(folder/'settings.json')
    latest=readjson(folder/f"fit-{settings['folds'][-1]['year']}.json")
    weight={k:float(v)*latest['extended']['cal'][1] for k,v in zip(settings['fields'],latest['extended']['coef'][1:])}
    gain=dict(zip(settings['fields'],latest['tree']['gain']))
    features=[dict(**x,coef=weight.get(x['feature']),gain=gain.get(x['feature'])) for x in meta.to_dict('records')]
    primary=overall['ALL_0']
    build=readjson(REPORT/'build.json') if not sample else dict(start=str(cal.trade_date.min().date()),end=str(cal.trade_date.max().date()),symbols=len(uni),calendar=len(cal),bars=int(uni.bar_count.sum()),universe=len(uni),unknown_events=0,events=0,flags=0,missing=[])
    record=dict(build=build,settings=settings,overview=overall,stocks=stocks,models=MODELS,titles=TITLES,
                features=features,groups=group_rows,all_scores=all_scores,n_factors=count_factors,
                npaired=int(pred.loc[pred.single.notna()&pred.up5.notna(),'sid'].nunique()),
                ntest=int(pred.loc[pred.up5.notna(),'sid'].nunique()),edges=EDGES.clip(0,1).tolist())
    if not sample and (REPORT/'audit.json').exists():
        check=readjson(REPORT/'audit.json')
        if check['bars']==build['bars']:record['audit']=check
    dump(folder/'report.json',record)
    rows=[]
    for k,d in overall.items():
        for j,m in enumerate(d['models']):
            p=d['models'][1]
            rows.append(dict(exchange=k.split('_')[0],year=k.split('_')[1],model=MODELS[j],n=d['n'],
                predict_nonup_only=1-d['up']/d['n'],positive_rate=m['positive_rate'],balanced=m['balanced'],
                up_recall=m['tpr'],nonup_recall=m['tnr'],
                accuracy=m['acc'],brier=m['bs'],logloss=m['loss'],accuracy_delta=m['acc']-p['acc'],
                brier_delta=m['bs']-p['bs'],acc_low=m['ci'][0][0] if m['ci'] else None,acc_high=m['ci'][0][1] if m['ci'] else None,
                bs_low=m['ci'][1][0] if m['ci'] else None,bs_high=m['ci'][1][1] if m['ci'] else None))
    pd.DataFrame(rows).to_csv(folder/'scores.csv',index=False,encoding='utf-8-sig',float_format='%.8f')
    print('配对',primary['n'],record['npaired'],'只')
    print(pd.DataFrame(rows).head(5).to_string(index=False))
    return record
def publish(folder):
    tpl=(ROOT/'web/template.html').read_text(encoding='utf8')
    data=(folder/'report.json').read_text(encoding='utf8').replace('<',r'\u003c')
    html=tpl.replace('/*STYLE*/',(ROOT/'web/style.css').read_text(encoding='utf8')).replace('/*SCRIPT*/',(ROOT/'web/app.js').read_text(encoding='utf8')).replace('/*DATA*/',data)
    tmp=ROOT/'preview.next.html'
    tmp.write_text(html,encoding='utf8')
    tmp.replace(ROOT/'index.html')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--sample',action='store_true')
    p.add_argument('--publish-only',action='store_true')
    args=p.parse_args()
    folder=DATA/('sample' if args.sample else 'reference')
    if not args.publish_only:evaluate(DATA/'sample.duckdb' if args.sample else DB,folder,args.sample)
    if (ROOT/'web/app.js').exists():publish(folder)
