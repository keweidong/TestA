"""Annual expanding training, one separate calibration year, same-day split for all stocks."""
from common import *
from factors import BASE
import time,argparse,gc
from dataclasses import dataclass
MODELS=['prior','single','pool','extended','tree']
YEARS=[2023,2024,2025,2026]
BASIC=list(BASE)

def sigmoid(z):
    return 1./(1+np.exp(-np.clip(z,-35.,35.)))

def fit(x,y,penalty):
    """L2 average logistic loss with an unpenalized intercept. Small Hessian in float64."""
    n,k=x.shape
    w=np.zeros(k+1)
    reg=np.full(k+1,penalty)
    reg[0]=0
    for j in range(12):
        g=np.zeros(k+1);h=np.zeros((k+1,k+1))
        for i in range(0,n,131072):
            b=x[i:i+131072]
            a=np.empty((len(b),k+1),np.float64)
            a[:,0]=1;a[:,1:]=b
            p=sigmoid(a@w)
            g+=a.T@(p-y[i:i+len(b)])
            h+=a.T@((p*(1-p))[:,None]*a)
        delta=np.linalg.solve(h/n+np.diag(reg),g/n+w*reg)
        w-=delta
        if np.max(np.abs(delta))<1e-6:break
    return w

def calibrator(score,y):
    a,b=fit(score.reshape(-1,1),y,.01)
    if b<0:
        m=float(y.mean())
        return [float(np.log(m/(1-m))),0.]
    return [float(a),float(b)]

def apply_cal(z,ab):
    return sigmoid(ab[0]+ab[1]*z)

def scale(x,mu,std):
    return np.clip((x-mu)/std,-5,5)

def logistic(tr,ca,te,save=True):
    x,y=tr
    mu=x.mean(0,dtype='float64').astype(np.float32)
    std=x.std(0,dtype='float64').astype(np.float32)
    std[std<1e-9]=1.
    z=scale(x,mu,std)
    w=fit(z,y,.05)
    del z
    def raw(v):
        return (scale(v,mu,std)@w[1:].astype(np.float32))+float(w[0])
    ab=calibrator(raw(ca[0]),ca[1])
    info=dict(center=mu.tolist(),scale=std.tolist(),coef=w.tolist(),cal=ab) if save else None
    return apply_cal(raw(te),ab),info

@dataclass
class Panel:
    names:list
    values:np.ndarray
    sid:np.ndarray
    tid:np.ndarray
    y:np.ndarray
    days:np.ndarray
    n:int

def load(db,fields):
    catalog=db.sql('select feature from factor_catalog').fetchnumpy()['feature'].tolist()
    if not fields or not set(fields)<=set(catalog) or len(fields)!=len(set(fields)):raise ValueError('因子列表无效')
    days=db.sql('select trade_date from calendar order by tid').fetchnumpy()['trade_date'].astype('datetime64[D]')
    n=db.sql('select count(*) from securities').fetchone()[0]
    obs=db.sql('select sid,tid,up5 from outcomes').fetchnumpy()
    all_y=np.full((n,len(days)),np.nan,'float32')
    all_y[obs['sid'],obs['tid']]=np.ma.filled(obs['up5'],np.nan)
    del obs
    # Keep the same complete-case panel across feature ablations.
    names=list(dict.fromkeys(BASIC+catalog))
    q='select sid,tid,'+','.join(names)+' from factors'
    a=db.sql(q).fetchnumpy()
    sid,tid=a.pop('sid'),a.pop('tid')
    x=np.empty((len(sid),len(names)),dtype='float32')
    for j,name in enumerate(names):x[:,j]=np.ma.filled(a.pop(name),np.nan)
    good=np.isfinite(x).all(axis=1)
    print('可用特征行数',int(good.sum()),'不完整',int((~good).sum()),flush=True)
    if not good.all():x,sid,tid=x[good],sid[good],tid[good]
    if (np.diff(sid)<0).any():
        order=np.argsort(sid,kind='stable')
        sid,tid,x=sid[order],tid[order],x[order]
    return Panel(names,x,sid,tid,all_y[sid,tid],days,n)

def split(panel,year):
    a,b,c=[int(np.searchsorted(panel.days,np.datetime64(f'{i}-01-01'))) for i in (year-1,year,year+1)]
    t=panel.tid
    known=np.isfinite(panel.y)
    return (np.flatnonzero((t+5<a)&known),np.flatnonzero((t>=a)&(t+5<b)&known),
            np.flatnonzero((t>=b)&(t<c)),np.flatnonzero((t+5<b)&known))

def slice_x(panel,idx,names):
    cols=[panel.names.index(n) for n in names]
    if cols==list(range(len(cols))):return panel.values[:,:len(cols)][idx]
    return panel.values[idx[:,None],np.array(cols)[None,:]]

def ranges(ids,n):
    bounds=np.r_[0,np.bincount(ids,minlength=n).cumsum()]
    return [slice(int(a),int(b)) for a,b in zip(bounds,bounds[1:])]

def linear_fold(panel,split_idx,fields,singles=False):
    tr,ca,te,_=split_idx
    x,c,t=(slice_x(panel,idx,fields) for idx in (tr,ca,te))
    y,u=panel.y[tr],panel.y[ca]
    p,info=logistic((x,y),(c,u),t)
    single=np.full(len(te),np.nan,np.float32)
    if singles:
        cuts=[ranges(panel.sid[idx],panel.n) for idx in (tr,ca,te)]
        for a,b,d in zip(*cuts):
            if d.stop==d.start or a.stop-a.start<240 or b.stop-b.start<80:continue
            if y[a].min()==y[a].max() or u[b].min()==u[b].max():continue
            single[d]=logistic((x[a],y[a]),(c[b],u[b]),t[d],False)[0]
    return p.astype('float32'),info,single

def tree_fold(panel,split_idx,fields,model_file):
    import lightgbm as lgb
    tr,ca,te,_=split_idx
    params=dict(objective='binary',learning_rate=.065,num_leaves=15,min_data_in_leaf=1200,
                lambda_l2=10.,feature_fraction=.9,max_bin=63,num_threads=6,seed=5829,
                force_col_wise=True,deterministic=True,verbosity=-1)
    ds=lgb.Dataset(slice_x(panel,tr,fields),label=panel.y[tr],feature_name=fields)
    booster=lgb.train(params,ds,num_boost_round=56)
    del ds
    raw=lambda idx:booster.predict(slice_x(panel,idx,fields),raw_score=True,num_threads=6)
    ab=calibrator(raw(ca),panel.y[ca])
    p=apply_cal(raw(te),ab)
    gain=booster.feature_importance(importance_type='gain')
    booster.save_model(str(model_file))
    return p.astype('float32'),dict(cal=ab,gain=(gain/max(1.,gain.sum())).tolist(),settings=params)

def run(dbpath,folder,selected=None,with_tree=True):
    folder.mkdir(parents=True,exist_ok=True)
    src=connect(dbpath,True)
    meta=src.sql("select * from factor_catalog").df()
    fields=meta.feature.tolist() if selected is None else selected
    panel=load(src,fields)
    src.close()
    print('开始计算',len(fields),now(),flush=True)
    out=connect(folder/'results.next.duckdb')
    folds=[]
    try:
        for year in YEARS:
            indices=split(panel,year)
            tr,ca,te,prior=indices
            if not len(te):continue
            if len(ca)==0 or len(tr)==0:raise ValueError("缺少完整的训练或校准期")
            assert panel.tid[tr].max()+5<panel.tid[ca].min() and panel.tid[ca].max()+5<panel.tid[te].min()
            obs=panel.sid[prior]
            cnt=np.bincount(obs,minlength=panel.n)
            sums=np.bincount(obs,panel.y[prior],minlength=panel.n)
            h=np.divide(sums,cnt,where=cnt>0,out=np.full(panel.n,float(sums.sum()/cnt.sum())))
            print(year,'训练',len(tr),'校准',len(ca),'预测',len(te),now(),flush=True)
            basic,b_info,single=linear_fold(panel,indices,BASIC,True)
            print(year,'联合与单股基准完成',np.isfinite(single).sum(),now(),flush=True)
            extended,e_info,_=linear_fold(panel,indices,fields)
            print(year,'扩展逻辑完成',now(),flush=True)
            if with_tree:
                tree,t_info=tree_fold(panel,indices,fields,folder/f'gbm-{year}.txt')
            else:tree,t_info=extended,{}
            sid=panel.sid[te]
            frame=pd.DataFrame(dict(sid=sid,tid=panel.tid[te],up5=panel.y[te],
                prior=h[sid].astype('float32'),single=single,pool=basic,extended=extended,tree=tree))
            for m in ['prior','pool','extended','tree']:
                v=frame[m].to_numpy()
                if not (np.isfinite(v)&(v>=0)&(v<=1)).all():raise ValueError(m+'概率异常')
            fold=dict(year=year,n_train=len(tr),n_cal=len(ca),n_test=len(te),n_companies=int(len(np.unique(panel.sid[tr]))),
                train_end=str(panel.days[panel.tid[tr].max()+5]),cal_start=str(panel.days[panel.tid[ca].min()]),
                cal_end=str(panel.days[panel.tid[ca].max()+5]),test_start=str(panel.days[panel.tid[te].min()]),
                test_end=str(panel.days[panel.tid[te].max()]))
            dump(folder/f'fit-{year}.json',dict(fold=fold,basic=BASIC,fields=fields,pool=b_info,extended=e_info,tree=t_info))
            add_table(out,'predictions',frame,len(folds)>0)
            folds.append(fold)
            print('已存储',year,now(),flush=True)
            del frame,indices,tr,ca,te,prior
            gc.collect()
        add_table(out,'folds',pd.DataFrame(folds))
        add_table(out,'active_factors',meta.loc[meta.feature.isin(fields)])
        out.execute('checkpoint')
    finally:out.close()
    (folder/'results.next.duckdb').replace(folder/'results.duckdb')
    dump(folder/'settings.json',dict(fields=fields,base=BASIC,folds=folds,tree=with_tree,created=now()))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--sample',action='store_true')
    p.add_argument('--config',type=Path)
    args=p.parse_args()
    selected=json.loads(args.config.read_text(encoding='utf-8-sig'))['fields'] if args.config else None
    dest=DATA/('sample' if args.sample else 'reference')
    if args.config:
        import uuid
        dest=DATA/'trials'/uuid.uuid4().hex[:12]
        print('试验目录',dest,flush=True)
    run(DATA/'sample.duckdb' if args.sample else DB,dest,selected)
    if args.config:
        from evaluate import evaluate
        evaluate(DATA/'sample.duckdb' if args.sample else DB,dest,args.sample)
