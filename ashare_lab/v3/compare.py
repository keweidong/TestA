"""Predefined attribution and sensitivity cases. No automatic search over parameters."""
from .engine import compare,run,tape,params,PLAIN,PRESETS
from .settings import OUT,DEFAULT,num,read,dump,now,np,pd
from .signals import signals
from v2.engine import backtest

def specs():
    return [
      ('base','第二版原策略','对照',PLAIN),
      ('buffer','仅降低换手','逐步加入',dict(risk=0,hard=0,trail=0,finance=0)),
      ('dynamic','低换手 + 动态仓位','逐步加入',dict(hard=0,trail=0,finance=0)),
      ('stopped','再加入止损','逐步加入',dict(finance=0)),
      ('full','第三版完整规则','逐步加入',{}),
      ('noStop','完整规则去止损','单项移除',dict(hard=0,trail=0)),
      ('noRisk','完整规则去动态仓位','单项移除',dict(risk=0)),
      ('noBuffer','完整规则去低换手','单项移除',dict(retain=1,rotate=100,band=0)),
      ('onlyFin','仅加财务因子','单独启用',dict(PLAIN,finance=DEFAULT['finance'])),
      ('onlyRisk','仅加动态仓位','单独启用',dict(PLAIN,risk=1)),
      ('onlyStop','仅加止损','单独启用',dict(PLAIN,hard=DEFAULT['hard'],trail=DEFAULT['trail']))]

def paired_stats(x):
    b,c=x['base'],x['current']
    return {k:num(c['stats'][k]-b['stats'][k]) for k in ['total','dd','turnover','fees','exposure']}
def test_bootstrap(base,cur):
    nav=np.array([[x[1] for x in s['path']] for s in (base,cur)])
    r=np.diff(np.log(nav),axis=1)
    rng=np.random.default_rng(31009)
    n=r.shape[1]
    idx=(rng.integers(0,n,size=(2000,(n+19)//20,1))+np.arange(20))%n
    z=idx.reshape(2000,-1)[:,:n]
    pa,pb=[np.column_stack((np.ones(len(z)),np.exp(np.cumsum(k[z],axis=1)))) for k in r]
    dd=lambda p:(p/np.maximum.accumulate(p,axis=1)-1).min(1)
    ci=lambda a:np.quantile(a,[.025,.975]).round(7).tolist()
    return dict(total=ci(pb[:,-1]-pa[:,-1]),drawdown=ci(dd(pb)-dd(pa)))
def analyse():
    t=tape()
    raw=compare({})
    original=read(OUT.parent/'v2'/'presets.json')
    assert original['created']==t.created
    book={};rows=[];stress=[];preset={};detail={}
    def save(k,title,kind,opts,x):
        dd=paired_stats(x)
        assert len(x['base']['path'])==len(x['current']['path'])
        obj=dict(key=k,title=title,group=kind,changes=opts,base=x['base']['stats'],current=x['current']['stats'],diff=dd)
        rows.append(dict(key=k,title=title,category=kind,**x['current']['config'],
             **{'v2_'+key:v for key,v in obj['base'].items()},**{'v3_'+key:v for key,v in obj['current'].items()},
             **{'delta_'+key:v for key,v in dd.items()}))
        print(title,*(round(obj['current'][k]*100,2) for k in ['total','dd','turnover','exposure']),
          '对比',*(round(dd[k]*100,2) for k in ['total','dd']),flush=True)
        return obj
    for k,title,kind,opts in specs():
        x=dict(base=raw['base'],current=run(opts))
        book[k]=save(k,title,kind,opts,x)
        detail[k]=x['current']
    for size in PRESETS:
        x=compare(dict(size=size))
        assert x['base']['stats']==original['results'][str(size)]['stats']
        replay=run(dict(PLAIN,size=size))
        assert [v[:6] for v in replay['path']]==x['base']['path']
        preset[str(size)]=x
        stress.append(save('size'+str(size),f'前 {size} 只','持仓数量',dict(size=size),x))
    dates=t.date
    samples=[
        ('noCost','无费用和滑点',dict(fee=0,slip=0,sell=0)),
        ('slip10','单边滑点 10 基点',dict(slip=10)),
        ('step10','10 日调仓',dict(step=10)),('step20','20 日调仓',dict(step=20)),
        ('early','2023 至 2024 年',dict(end=max(d for d in dates if d.startswith('2024')))),
        ('late','2025 至 2026 年',dict(start=min(d for d in dates if d.startswith('2025'))))]
    for k,title,opts in samples:
        stress.append(save(k,title,'压力检验',opts,compare(opts)))
    info=read(OUT/'finance.json')
    check=test_bootstrap(raw['base'],raw['current'])
    print('区间',check)
    path=[dict(day=b[0],v2_nav=b[1],v3_nav=x[1],benchmark=b[2],v2_dd=b[3],v3_dd=x[3],v2_exposure=b[4],v3_exposure=x[4],
               v3_holding=x[5],v3_risk_target=x[6],v3_turnover=x[7],v3_cost=x[8],v3_stops=x[9])
          for b,x in zip(raw['base']['path'],raw['current']['path'])]
    pd.DataFrame(path).to_csv(OUT/'nav.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(rows).to_csv(OUT/'comparison.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'comparison.json',dict(data=info['created'],source=t.created,generated=now(),defaults=DEFAULT,base=PLAIN,
            book=book,stress=stress,ci=check))
    dump(OUT/'presets.json',preset)
    dump(OUT/'cases.json',detail)
    print('完成',now())
if __name__=='__main__':analyse()
