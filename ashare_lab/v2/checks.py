"""Run paired cross-version checks and fixed sensitivity tests without tuning the models."""
from .common2 import *
import duckdb
from .engine import backtest
def check():
    con=duckdb.connect(':memory:',config={'threads':4,'memory_limit':'3GB'})
    for schema,path in [('base',DATA/'reference'/'results.duckdb'),('model',FORECASTS),('src',DB)]:
        con.execute(f"""ATTACH '{str(path).replace("'","''")}' AS {schema} (READ_ONLY)""")
    q=con.sql("""select r.tid, count(*) n,sum((r.return5>0)::int) nup,
    sum(((r.pup>0.5)=(r.return5>0))::int) correct2,sum(((v.tree>0.5)=(r.return5>0))::int) correct1,
    sum(power(r.pup-v.up5,2)) sse2,sum(power(v.tree-v.up5,2)) sse1
    from model.rankings r join base.predictions v using(tid,sid)
    where r.return5 is not null and v.up5 is not null group by r.tid order by 1""").df()
    valid=con.sql("""select count(*) total,count(distinct r.sid) stocks, count(r.return5) known,
       count(*) filter(where r.return5 is distinct from y.return5) mismatches,
       count(*) filter(where not (pbeat between 0 and 1 and pup between 0 and 1)) bad
       from model.rankings r left join src.outcomes y using(sid,tid)""").df().iloc[0].to_dict()
    assert valid['mismatches']==0 and valid['bad']==0
    m=read(OUT/'models.json')
    assert q.n.sum()==valid['known']==m['overall']['up']['n']
    assert len(q)==m['overall']['market']['n']
    n=len(q);rng=np.random.default_rng(8119)
    z=(rng.integers(0,n,size=(2000,(n+19)//20,1))+np.arange(20))%n
    z=z.reshape(len(z),-1)[:,:n]
    def paired(v1,v2):
        w=q.n.to_numpy()
        delta=(v2-v1).to_numpy()
        return dict(v1=num(v1.sum()/w.sum()),v2=num(v2.sum()/w.sum()),delta=num(delta.sum()/w.sum()),
                    ci=np.quantile(delta[z].sum(axis=1)/w[z].sum(axis=1),[.025,.975]).round(7).tolist())
    g=np.array([d['groups'] for d in m['daily'] if d['groups']])
    spread=g[:,0,1]-g[:,-1,1]
    stats=dict(created=m['created'],counts={k:int(v) for k,v in valid.items()},
        accuracy=paired(q.correct1,q.correct2),brier=paired(q.sse1,q.sse2),
        groups=g.mean(0).round(7).tolist(),spread=num(spread.mean()),
        spreadCI=np.quantile(spread[z].mean(1),[.025,.975]).round(7).tolist())
    print('同样本核验',stats)
    specs=[('默认',{}),('关闭费用和滑点',dict(fee=0,slip=0,sell=0)),('滑点提高至单边10基点',dict(slip=10)),
       ('启用大盘过滤',dict(gate=1)),('个股上涨概率排序',dict(order='up')),('近5日动量排序',dict(order='momentum'))]
    checks=[]
    for title,params in specs:
        r=backtest(params)
        print(title,r['stats']['total'],r['stats']['dd'])
        checks.append(dict(title=title,**r['config'],**r['stats']))
    pd.DataFrame(checks).to_csv(OUT/'sensitivity.csv',index=False,encoding='utf-8-sig')
    stats['checks']=checks
    dump(OUT/'comparison.json',stats)
    con.close()
if __name__=='__main__':check()
