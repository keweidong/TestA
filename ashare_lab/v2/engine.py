"""Long-only, cash-constrained opening auction simulation, with blocked orders and T+1."""
from .tape import tape
from .common2 import *
from collections import Counter
from math import floor,sqrt
from functools import lru_cache

CAPITAL=1000000.0
DEFAULTS=dict(size=20,step=5,order='beat',gate=0,fee=3,slip=5,sell=5)
REASONS=['成交','开盘涨停','开盘跌停','无行情','公司事件待核','退市核销','不足起买量']
def options(query,t):
    conf=dict(DEFAULTS,start=t.date[0],end=t.date[-1])
    if not set(query)<=set(conf):raise ValueError('未知参数')
    for k,v in query.items():
        if k in ('start','end','order'):conf[k]=v
        elif k in ('size','gate','step'):conf[k]=int(v)
        else:conf[k]=float(v)
    if conf['order'] not in ('beat','up','momentum') or conf['size'] not in (10,20,50,100):raise ValueError('无效排序或持仓数')
    if conf['step'] not in (1,5,10,20) or conf['gate'] not in (0,1):raise ValueError('无效调仓间隔或大盘开关')
    if any(not 0<=conf[k]<=100 for k in ('fee','slip','sell')):raise ValueError('费用应在 0 到 100 个基点之间')
    if conf['start'] not in t.date or conf['end'] not in t.date or conf['start']>=conf['end']:raise ValueError('请选择有效起止交易日')
    return conf

def summarize(path,turnover,cost,periods):
    nav=np.array([row[1] for row in path])
    bench=np.array([row[2] for row in path])
    ret=nav[1:]/nav[:-1]-1
    intervals=np.diff(np.r_[nav[periods],nav[-1]])/nav[periods]
    win=intervals[intervals>0]
    loss=intervals[intervals<0]
    vol=ret.std(ddof=1) if len(ret)>1 else 0.
    annual=num(np.exp(np.log(nav[-1])*242/len(ret))-1) if nav[-1]>0 and len(ret)>=20 else None
    return dict(total=num(nav[-1]-1),annual=annual,bench=num(bench[-1]-1),excess=num(nav[-1]-bench[-1]),
        dd=num(np.min(nav/np.maximum.accumulate(nav)-1)),vol=num(vol*sqrt(242)),
        sharpe=num(ret.mean()/vol*sqrt(242),3) if vol>1e-12 and len(ret)>=20 else None,
        win=num((intervals>0).mean()),payoff=num(-win.mean()/loss.mean(),3) if len(win)*len(loss)>0 else None,
        turnover=num(turnover/len(periods)),fees=num(cost,2),rounds=len(periods),days=len(ret),
        exposure=num(np.mean([p[4] for p in path[1:]])))

def simulate(t,conf,ledger=False):
    beg=t.date.index(conf['start']);end=t.date.index(conf['end'])
    n=conf['size'];step=conf['step']
    orders=getattr(t,conf['order'])
    buycost=(conf['fee']+conf['slip'])/10000.
    sellcost=buycost+conf['sell']/10000.
    cash=CAPITAL;hold={};pending={};costs=turn=0.
    logs=[];count=Counter();rounds=[];peak=1.
    path=[[t.date[beg],1.,1.,0.,0.,0]]
    def record(j,i,s,side,state=0,amount=0.,fee=0.,units=0.):
        count[side if state==0 else REASONS[state]]+=1
        row=[t.date[j],t.date[i],int(s),side,REASONS[state],num(t.op[i,s],2),num(amount,2),num(fee,2),num(units,2)]
        if ledger or len(logs)<36:logs.append(row)
        else:logs.pop(0);logs.append(row)
    for i in range(beg+1,end+1):
        j=i-1
        renew=(j-beg)%step==0
        state=t.state[i];op=t.op[i];mu=t.mult[i];cl=t.close[i]
        for s in list(hold):
            if state[s]==5:
                record(j,i,s,'核销',5,hold.pop(s)*t.close[i-1,s])
                pending.pop(s,None)
            elif state[s]==4:count['持有待核事件']+=1
        def mark(s):
            return op[s]*mu[s] if np.isfinite(op[s]) else t.close[i-1,s]
        gross=cash+sum(q*mark(s) for s,q in hold.items())
        if renew:
            rounds.append(j-beg)
            blocked=conf['gate'] and t.market[j]<=.5
            if blocked:count['关闭买入期']+=1
            chosen=[] if blocked else [int(s) for s in orders[j,:n]]
            targets=set(chosen)
            # Reconsider the whole book only on a scheduled trade. An intervening
            # suspension must never cause a holding or its losses to disappear.
            pending={}
            target=gross/n
            for s,q in hold.items():
                if s not in targets:
                    pending[s]=(j,q)
                elif np.isfinite(op[s]):
                    excess=floor((q*mark(s)-target)/op[s]/100+1e-8)*100
                    if excess>=100:pending[s]=(j,min(q,excess/mu[s]))
        turnover=0.
        for s,(signal,q) in list(pending.items()):
            if state[s] in (2,3,4):
                record(signal,i,s,'卖出',int(state[s]))
                continue
            value=q*mark(s);fee=value*sellcost
            cash+=value-fee;costs+=fee;turnover+=value
            record(signal,i,s,'卖出',0,value,fee,q*mu[s])
            hold[s]-=q
            if hold[s]<=1e-7:del hold[s]
            del pending[s]
        if renew:
            for s in chosen:
                if s in pending:continue
                q=hold.get(s,0.)
                if state[s] in (1,3,4,5):
                    if not q or q*mark(s)<target:record(j,i,s,'买入',int(state[s]) if state[s]!=5 else 3)
                    continue
                amount=min(cash/(1+buycost),target-q*mark(s))
                units=floor(amount/op[s]/100+1e-8)*100
                if units<t.lot[s]:
                    if not q:record(j,i,s,'买入',6)
                    continue
                value=units*op[s];fee=value*buycost
                cash-=value+fee;costs+=fee;turnover+=value
                hold[s]=q+units/mu[s]
                record(j,i,s,'买入',0,value,fee,units)
        invested=sum(q*cl[s] for s,q in hold.items())
        amount=cash+invested
        if not (cash>=-.0001 and np.isfinite(amount) and amount>0):raise ArithmeticError('账户金额异常')
        nav=amount/CAPITAL;peak=max(peak,nav)
        turn+=turnover/(2*gross) if gross else 0.
        path.append([t.date[i],nav,t.bench[i]/t.bench[beg],nav/peak-1,invested/amount,len(hold)])
    if ledger:return logs
    stats=summarize(path,turn,costs,rounds)
    years=[]
    net0=bench0=1.
    for z,p in enumerate(path):
        if z==0 or (z+1<len(path) and path[z+1][0][:4]==p[0][:4]):continue
        years.append([p[0][:4],num(p[1]/net0-1),num(p[2]/bench0-1)])
        net0=p[1];bench0=p[2]
    for i,a in enumerate(path):path[i]=[a[0],*map(num,a[1:5]),a[5]]
    positions=sorted([[int(s),num(q*t.close[end,s]/amount)] for s,q in hold.items()],key=lambda a:-a[1])
    return dict(config=conf,stats=stats,path=path,counts=dict(count),years=years,recent=logs[::-1],positions=positions)

@lru_cache(maxsize=24)
def cached(items):
    return simulate(tape(),dict(items))

def backtest(q):
    return cached(tuple(sorted(options(q,tape()).items())))

def presets():
    t=tape()
    results={}
    for size in (10,20,50,100):
        x=backtest(dict(size=size))
        results[str(size)]=x
        print('前',size,x['stats'],x['counts'],flush=True)
        pd.DataFrame(x['path'],columns=['date','nav','benchmark','drawdown','exposure','count']).to_csv(
            OUT/f'nav-{size}.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'presets.json',dict(created=t.created,results=results))
    pd.DataFrame([dict(**x['config'],**x['stats']) for x in results.values()]).to_csv(OUT/'strategies.csv',index=False,encoding='utf-8-sig')
if __name__=='__main__':presets()
