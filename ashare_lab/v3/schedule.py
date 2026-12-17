"""Robustness to the arbitrary first date in the five-session review cycle."""
from .engine import run,tape,params
from .settings import dump,OUT,read,pd,np,num,now
from .compare import specs
from v2.engine import backtest

def check():
    t=tape();results=[]
    for n in [20,50]:
        for ix in range(5):
            d=t.date[ix]
            config=dict(start=d,size=n)
            base=backtest(config)
            for k,title,_,opts in specs()[:5]:
                out=base if k=='base' else run(dict(config,**opts))
                b=base['stats'];s=out['stats']
                results.append(dict(start=d,size=n,phase=ix,case=k,name=title,total=s['total'],dd=s['dd'],turnover=s['turnover'],
                            delta=num(s['total']-b['total']),risk=num(s['dd']-b['dd'])))
        print('调仓起点',n,now(),flush=True)
    df=pd.DataFrame(results)
    df.to_csv(OUT/'start_dates.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'start_dates.json',dict(data=read(OUT/'finance.json')['created'],rows=results))
    for n in [20,50]:
        print(df[df['size']==n].pivot(index='start',columns='case',values='total').round(4))
        print(df[df['size']==n].assign(both=(df.delta>0)&(df.risk>0)).groupby('case').both.sum())
if __name__=='__main__':check()
