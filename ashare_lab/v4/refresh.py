"""Append closed market sessions for paper accounts without rewriting any test-day signals."""
from .settings import *
from .market import extensions
from .prepare import CACHE,market_data,slice_period
from .walk import periods,masks,stock_fit
from ingest import load_panel,readfile,universe
from fetch import job,get,PAUSE
from train import apply_cal
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
import gzip,tempfile

LOCAL=timezone(timedelta(hours=8))
def cutoff(stamp):
    return (stamp.date()-timedelta(days=int(stamp.hour<16))).isoformat()
def score(x,model,ab):
    z=model.predict(x,raw_score=True,num_threads=5)
    return apply_cal(z,ab).astype('float32'),z.astype('float32')

def append_ranks(a,u,cal,off):
    import lightgbm as lgb
    days=cal.trade_date.to_numpy('datetime64[D]')
    mat=np.zeros((len(days)-off,len(u)),dtype='int16')
    pr=np.full(mat.shape,np.nan,'float32')
    for key,bounds in periods(str(days[-1])):
        start,calib,test,end=np.searchsorted(days,bounds)
        if end<=off:continue
        known=MODELS/key
        if (known/'fold.json').is_file():
            fields,r=slice_period(a,u,cal,np.arange(max(test,off),end))
            meta=read(known/'fold.json')
            assert fields==meta['fields'] and meta['calThrough']<str(days[test])
            p,z=score(r['x'],lgb.Booster(model_file=str(known/'model.txt')),meta['settings']['cal'])
            tid=r['tid'];sid=r['sid']
        else:
            parts=[]
            for lo in range(start,end,242):
                fields,r=slice_period(a,u,cal,np.arange(lo,min(end,lo+242)))
                parts.append(r)
            r={k:np.concatenate([q[k] for q in parts]) for k in parts[0]}
            parts.clear()
            idx=masks(r['tid'],r['y'],days,bounds)
            p,z,_=stock_fit(r['x'],r['y'],idx,fields,None)
            tid=r['tid'][idx[2]];sid=r['sid'][idx[2]]
        cuts=edges(tid)
        for i,j in zip(cuts,cuts[1:]):
            row=int(tid[i])-off
            if row<0:continue
            s=sid[i:j]
            mat[row,s[np.argsort(-z[i:j],kind='stable')]]=np.arange(1,len(s)+1)
            pr[row,s]=p[i:j]
    if mat.max(1).min()<100 or not np.isfinite(pr[mat>0]).all():raise ValueError('截面信号不完整')
    return mat,pr

def latest():
    files=extensions()
    return files[-1].stem if files else BASE_DATE

def update():
    through=cutoff(datetime.now(LOCAL))
    after=latest()
    if after>=through:
        print('已覆盖最近可用收盘',after);return
    ref=get('sh000300',through)
    if not ref or not any(x[0]==after for x in ref):raise ValueError('无法检验沪深 300 日历的连续性')
    news=[x for x in ref if after<x[0]<=through]
    if not news:
        print('没有新的完整交易日',after);return
    last=news[-1][0]
    path=RAW/'v4-updates'/last
    path.mkdir(exist_ok=True,parents=True)
    indexfile=path/'000300.SH.json.gz'
    if indexfile.exists() and readfile(indexfile)!=news:raise ValueError('当批指数缓存与日期不符')
    indexfile.write_bytes(gzip.compress(encode_bars(news),mtime=0))
    u=universe()
    selected=u[(u.list_date<=BASE_DATE)&(u.delist_date.isna()|(u.delist_date>after))]
    def fetch(code):
        return job(dict(symbol=code),path,last)
    with ThreadPoolExecutor(max_workers=5) as ex:
        for i,state in enumerate(ex.map(fetch,selected.symbol),1):
            if state not in ['cached','fetched'] or PAUSE.is_set():raise RuntimeError('行情未完整取得，可稍后续传')
            if i%300==0:print(i,len(selected),now(),flush=True)
    if latest()!=after:raise RuntimeError('行情已由其他进程更新')
    prior=[CACHE,RAW/BASE_DATE]+[RAW/'v4-updates'/x.stem for x in extensions()]
    u,cal,a,_,_,_=load_panel(path,prior=prior)
    stocks=read(TAPE/'metadata.json')['stocks']
    if u.symbol.tolist()!=[s[0] for s in stocks]:raise ValueError('证券清单变动，请保留第四版原证券编号')
    FORWARD.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=FORWARD) as root:
        off=market_data(a,u,cal,Path(root),news[0][0])
        if np.isfinite(a['open_px'][:,off:]).sum(0).min()<len(selected)*.90:raise ValueError('新交易日行情覆盖不足')
        rank,prob=append_ranks(a,u,cal,off)
        dest=Path(root)/'days.npz'
        np.savez_compressed(dest,after=after,days=[r[0] for r in news],rank=rank,prob=prob,
            **{k:np.load(Path(root)/(k+'.npy'),allow_pickle=False) for k in LIVE_KEYS if k not in ('rank','prob')})
        if latest()!=after:raise RuntimeError('行情已更新，停止重复提交')
        dest.rename(FORWARD/(last+'.npz'))
    print('追加完成',len(news),last,'请在模拟持仓中刷新并推进账户。')
def encode_bars(rows):
    return json.dumps(rows,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
if __name__=='__main__':update()
