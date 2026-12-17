"""Build a single, versioned local DuckDB. The only disk inputs are cached data."""
from common import *
from datetime import date
import re,gzip,argparse,hashlib,time,gc

FIELDS=['open_px','close_px','high_px','low_px','volume_lots','turnover_pct','amount_wan']
EVENT_PATTERN=re.compile(r'10(送|转|派)([0-9]+(?:\.[0-9]+)?)(?:股|元)')
def corporate(event):
    text=event.get('FHcontent','')
    parts=EVENT_PATTERN.findall(text)
    residue=EVENT_PATTERN.sub('',text).replace('增加特别派息','').strip(' ,，')
    if not parts or residue:return 0.,0.,False
    bonus=sum(float(v) for tag,v in parts if tag!='派')/10
    cash=sum(float(v) for tag,v in parts if tag=='派')/10
    return cash,bonus,True

def universe():
    s=pd.read_csv(RAW/'universe.csv',dtype=str,keep_default_na=False,encoding='utf-8-sig')
    s=s.loc[s.curr_type.eq('CNY'),['symbol','name','exchange','market','industry','list_status','list_date','delist_date','observed_date']].sort_values('symbol').reset_index(drop=True)
    if s.symbol.duplicated().any():raise ValueError("重复证券代码")
    for c in ['list_date','delist_date','observed_date']:
        s[c]=pd.to_datetime(s[c],format='%Y%m%d',errors='coerce')
    s['sid']=np.arange(len(s),dtype=np.int32)
    return s

def readfile(path):
    return json.loads(gzip.decompress(path.read_bytes()))
def load_panel(folder,only=None,prior=()):
    uni=universe()
    # Optional non-overlapping index calendars allow version 4 to extend the cache.
    # Individual series can contain older observations after a suspension.
    sources=[*prior,folder]
    calendars=[readfile(p/'000300.SH.json.gz') for p in sources]
    idx=[r for block in calendars for r in block]
    days=[r[0] for r in idx]
    if days!=sorted(set(days)) or len(days)<500:raise ValueError("指数日历错误")
    calendar=pd.DataFrame(dict(tid=np.arange(len(days),dtype=np.int32),trade_date=pd.to_datetime(days),
                               index_close=[float(r[2]) for r in idx]))
    uni=uni.loc[uni.list_date.le(calendar.trade_date.max()) & (uni.delist_date.isna() | uni.delist_date.ge(calendar.trade_date.min()))].copy()
    if only:
        uni=uni.loc[uni.symbol.isin([p.name.split('.json')[0] for p in sorted(folder.glob('*.json.gz'))])].head(only).copy()
    uni.reset_index(drop=True,inplace=True)
    uni.sid=np.arange(len(uni),dtype=np.int32)
    N,T=len(uni),len(days)
    lookup={day:j for j,day in enumerate(days)}
    a={name:np.full((N,T),np.nan,np.float32) for name in FIELDS+['adj_close']}
    a['event_yield']=np.zeros((N,T),np.float32)
    a['uncertain']=np.zeros((N,T),bool)
    actions=[];missing=[];issues=[];dups=0
    for k,r in enumerate(uni.itertuples()):
        files=[(p/(r.symbol+'.json.gz'),block[0][0],block[-1][0]) for p,block in zip(sources,calendars)]
        files=[x for x in files if x[0].exists()]
        if not files:missing.append(r.symbol);continue
        first=max(r.list_date.strftime('%Y-%m-%d'),'2021-11-15' if r.exchange=='BJ' else days[0])
        last=r.delist_date.strftime('%Y-%m-%d') if pd.notna(r.delist_date) else days[-1]
        raw=[v for file,a0,b0 in files for v in readfile(file) if a0<=v[0]<=b0]
        sub=[x for x in raw if first<=x[0]<=last and x[0] in lookup]
        if not sub:missing.append(r.symbol);continue
        pos=np.array([lookup[x[0]] for x in sub])
        if (np.diff(pos)<=0).any():raise ValueError('重复或乱序 '+r.symbol)
        try: v=np.asarray([x[1:6]+x[7:9] for x in sub],dtype='float64')
        except ValueError:
            v=pd.DataFrame([x[1:6]+x[7:9] for x in sub]).apply(pd.to_numeric,errors='coerce').to_numpy()
        o,c,h,l,vol,turn,amt=v.T
        valid=(np.isfinite(v[:,:5]).all(1)&(v[:,:5]>0).all(1)&(h>=np.maximum(o,c)-.0001)&(l<=np.minimum(o,c)+.0001))
        if not valid.all():
            issues.extend((k,pos[i],'无效或零量日线') for i in np.where(~valid)[0])
        mult=np.ones(len(pos))
        for i,x in enumerate(sub):
            if not x[6]:continue
            cash,bonus,ok=corporate(x[6])
            if i and ok and valid[i-1] and c[i-1]>cash:
                ref=np.floor(((c[i-1]-cash)/(1+bonus))*100+0.5000001)/100
                if ref>0:
                    mult[i]=c[i-1]/ref
                    a['event_yield'][k,pos[i]]=cash/c[i-1]
                else:ok=False
            else:ok=False
            if not ok:a['uncertain'][k,pos[i]]=True
            actions.append((k,int(pos[i]),x[6].get('FHcontent',''),cash,bonus,ok))
        for j,key in enumerate(FIELDS):
            a[key][k,pos[valid]]=v[valid,j]
        a['adj_close'][k,pos[valid]]=(c*mult.cumprod())[valid]
        if k%700==0:print('读取',k,'/',N,now(),flush=True)
    # 缺失值只标记，不在全历史无条件填充。股价跳跃本身不作为删除未来样本的依据。
    actions=pd.DataFrame(actions,columns=['sid','tid','description','cash','bonus','resolved'])
    uni['bar_count']=np.isfinite(a['close_px']).sum(axis=1).astype('int32')
    print("缺失",len(missing),"无效K线",len(issues),"事件",len(actions),flush=True)
    return uni,calendar,a,actions,issues,missing

def put_panel(db,name,arrays,mask):
    rows=0
    for start in range(0,len(mask),300):
        ii,tt=np.where(mask[start:start+300])
        if not len(ii):continue
        ii+=start
        data={'sid':ii.astype('int32'),'tid':tt.astype('int32')}
        data.update({k:v[ii,tt] for k,v in arrays.items()})
        add_table(db,name,pd.DataFrame(data),rows>0)
        rows+=len(ii)
    print(name,rows,flush=True)

def build(folder,dest,only=None):
    import factors
    uni,cal,a,actions,issues,missing=load_panel(folder,only)
    if not only and len(missing)>max(100,len(uni)*.05):
        raise ValueError(f'缓存不全，缺 {len(missing)} 只，先续传')
    db=connect(dest)
    try:
        add_table(db,'securities',uni)
        add_table(db,'calendar',cal)
        add_table(db,'corporate_actions',actions)
        add_table(db,'quality_flags',pd.DataFrame(issues,columns=['sid','tid','issue']))
        valid=np.isfinite(a['close_px'])
        put_panel(db,'bars',a,valid)
        x,labels,meta=factors.compute(uni,cal,a)
        put_panel(db,'factors',x,valid & np.isfinite(x['r20']))
        put_panel(db,'outcomes',labels,valid)
        add_table(db,'factor_catalog',pd.DataFrame(meta))
        db.execute('''CREATE OR REPLACE VIEW daily AS SELECT u.symbol,u.name,c.trade_date,b.* FROM bars b
             JOIN securities u USING(sid) JOIN calendar c USING(tid)''')
        db.execute('''CREATE OR REPLACE VIEW research AS SELECT u.symbol,c.trade_date,f.*,y.return5,y.up5
             FROM factors f JOIN securities u USING(sid) JOIN calendar c USING(tid)
             JOIN outcomes y USING(sid,tid)''')
        db.execute('CHECKPOINT')
        print(db.execute("select exchange,count(*),sum(bar_count),count(*) filter(where bar_count>0) from securities group by 1").fetchall())
    finally:db.close()
    if not only:
        (REPORT/'missing.txt').write_text('\n'.join(missing),encoding='utf8')
        dump(REPORT/'build.json',dict(start=str(cal.trade_date.min().date()),end=str(cal.trade_date.max().date()),snapshot=folder.name,
            bars=int(valid.sum()),symbols=int(sum(uni.bar_count.gt(0))),calendar=len(cal),universe=len(uni),flags=len(issues),
            missing=missing,unknown_events=int((~actions.resolved).sum()),events=len(actions),stamp=now(),
            universe_sha=hashlib.sha256((RAW/'universe.csv').read_bytes()).hexdigest()))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--end',default='2026-12-16')
    p.add_argument('--sample',type=int)
    args=p.parse_args()
    date.fromisoformat(args.end)
    dest=DATA/('sample.duckdb' if args.sample else 'ashare.next.duckdb')
    build(RAW/args.end,dest,args.sample)
    if not args.sample:dest.replace(DB)
