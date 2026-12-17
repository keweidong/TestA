"""Close signal -> next open. Includes daily exits, lockouts and actual cash accounting."""
from .settings import *
from .signals import signals,ordering,pick,weights,risk_budget,stop_reason
from v2.engine import REASONS,summarize,backtest as baseline
from collections import Counter,deque
from math import floor
from functools import lru_cache

def simulate(t,a,rank,top,p,ledger=False,*,capital=CAPITAL,account=None):
    beg,end=t.date.index(p['start']),t.date.index(p['end'])
    step=p['step'];n=p['size']
    buy_fee=(p['fee']+p['slip'])/10000
    sell_fee=buy_fee+p['sell']/10000
    book={};pending={};stops={};cool={}
    cash=float(capital);peak=1.;total_cost=turn=0.
    counts=Counter();reasons=Counter()
    path=[[t.date[beg],1.,1.,0.,0.,0,0.,0.,0.,0]]
    rounds=[];recent=deque(maxlen=None if ledger or account is not None else 30);history=[]
    target=0.;turns=0
    def record(j,i,s,side,why,state=0,amount=0.,fee=0.,units=0.):
        counts[side if state==0 else REASONS[state]]+=1
        if state==0:reasons[why]+=1
        recent.append([t.date[j],t.date[i],int(s),side,why,REASONS[state],num(t.op[i,s],2),
                       num(amount,2),num(fee,2),num(units,2),int(rank[j,s]) or None])
    for i in range(beg+1,end+1):
        j=i-1
        scheduled=(j-beg)%step==0
        fired=0
        # All decisions below use data through the signal close, even for a blocked order.
        for s,b in book.items():
            if s in stops or t.state[j,s] in (3,4,5):continue
            last=float(t.close[j,s]);b[2]=max(last,b[2])
            why=stop_reason(last,b[1],b[2],p)
            if why:
                history.append([t.date[j],None,int(s),why,num(last/b[1]-1),num(last/b[2]-1),0,None])
                stops[s]=(j,why,len(history)-1)
                fired+=1
        if scheduled:
            rounds.append(j-beg)
            cool={s:k for s,k in cool.items() if k>=i}
            chosen,missing=pick(book.keys(),rank[j],top[j],set(cool)|set(stops),p)
            counts['缺少当期信号']+=missing
            counts['保留原持仓']+=sum(s in book for s in chosen)
            target=risk_budget(a.index[j],p)
            allocation=weights(chosen,target,a.vol[j],p)
            if target==0:chosen=[];allocation={}
            pending={}   # ordinary sells are reconsidered, stops are irrevocable
        state=t.state[i];op=t.op[i];mu=t.mult[i];cl=t.close[i]
        for s in list(book):
            if state[s]==5:
                record(j,i,s,'核销','退市',5,book[s][0]*t.close[j,s])
                del book[s];pending.pop(s,None)
                if s in stops:
                    _,_,u=stops.pop(s)
                    history[u][1]=t.date[i];history[u][7]='核销'
            elif state[s]==4:counts['持有待核事件']+=1
        def price(s):
            return op[s]*mu[s] if np.isfinite(op[s]) else t.close[j,s]
        gross=cash+sum(b[0]*price(s) for s,b in book.items())
        if scheduled:
            for s,b in book.items():
                if s not in allocation:
                    pending[s]=(j,b[0],'移出组合' if target else '风险清仓')
                elif np.isfinite(op[s]):
                    goal=gross*allocation[s];amt=b[0]*price(s)
                    if amt>goal*(1+p['band']*.01):
                        trim=floor((amt-goal)/op[s]/100+1e-8)*100
                        if trim>=100:pending[s]=(j,min(b[0],trim/mu[s]),'调整权重')
        for s,(signal,why,k) in stops.items():
            pending[s]=(signal,book[s][0],why)
        traded=0.
        for s,(signal,q,why) in list(pending.items()):
            if state[s] in (2,3,4):
                record(signal,i,s,'卖出',why,int(state[s]))
                if s in stops:history[stops[s][2]][6]+=1
                continue
            proceeds=q*price(s);fee=proceeds*sell_fee
            cash+=proceeds-fee;total_cost+=fee;traded+=proceeds
            record(signal,i,s,'卖出',why,0,proceeds,fee,q*mu[s])
            b=book[s]
            if s in stops:
                _,_,k=stops.pop(s)
                history[k][1]=t.date[i]
                history[k][7]=num(price(s)*(1-sell_fee)/b[1]-1)
                cool[s]=i+p['cool']
            b[0]-=q
            if b[0]<=1e-7:del book[s]
            del pending[s]
        if scheduled:
            for s in chosen:
                if s in pending or s in stops:continue
                b=book.get(s);q=b[0] if b else 0.
                if b is None and p.get('strict_cap',False) and len(book)>=n:
                    counts['已达持仓上限']+=1
                    continue
                goal=gross*allocation[s]
                why='调整权重' if b else '新入选'
                if state[s] in (1,3,4,5):
                    if not q or q*price(s)<goal:record(j,i,s,'买入',why,3 if state[s]==5 else int(state[s]))
                    continue
                if b and q*price(s)>=goal*(1-p['band']*.01):continue
                amount=min(cash/(1+buy_fee),goal-q*price(s))
                shares=floor(amount/op[s]/100+1e-8)*100
                if shares<t.lot[s]:
                    if not q:record(j,i,s,'买入',why,6)
                    continue
                value=shares*op[s];fee=value*buy_fee
                cash-=value+fee;total_cost+=fee;traded+=value
                new=q+shares/mu[s]
                # Cost basis and trailing high are expressed in adjusted price units.
                cost=((q*b[1] if b else 0.)+value+fee)/new
                book[s]=[new,cost,b[2] if b else 0.,b[3] if b else i]
                record(j,i,s,'买入',why,0,value,fee,shares)
        invested=sum(b[0]*cl[s] for s,b in book.items())
        wealth=cash+invested
        if not (cash>=-.0001 and np.isfinite(wealth) and wealth>0):raise ArithmeticError('资金余额异常')
        nav=wealth/capital;peak=max(peak,nav)
        today=traded/(2*gross) if gross else 0.
        turn+=today
        if traded>0:turns+=1
        path.append([t.date[i],nav,t.bench[i]/t.bench[beg],nav/peak-1,invested/wealth,len(book),
                     target,today,total_cost,fired])
    if account is not None:
        account.update(book=book,pending=pending,cash=cash,fees=total_cost,path=path,
                       orders=list(recent),turn=turn,rounds=rounds,counts=dict(counts))
        return account
    if ledger:return list(recent)
    metrics=summarize(path,turn,total_cost,rounds)
    metrics.update(stops=len(history),exits=sum(isinstance(s[7],float) for s in history),
                   blocked=sum(s[6] for s in history),tradedDays=turns,annualTurn=num(turn*242/(end-beg)))
    yr=[];prev=ref=1.
    for k,row in enumerate(path):
        if not k or (k+1<len(path) and path[k+1][0][:4]==row[0][:4]):continue
        yr.append([row[0][:4],num(row[1]/prev-1),num(row[2]/ref-1)])
        prev,ref=row[1],row[2]
    positions=[]
    for s,b in book.items():
        last=t.close[end,s]
        positions.append([int(s),num(b[0]*last/wealth),num(last/b[1]-1),num(last/max(last,b[2])-1),
                          t.date[b[3]],int(rank[end,s]) or None,num(a.quality[end,s]) if a.cov[end,s] else None])
    rounded=[[r[0],*map(num,r[1:5]),r[5],num(r[6]),num(r[7]),num(r[8],2),r[9]] for r in path]
    return dict(config=p,stats=metrics,years=yr,counts=dict(counts),reasons=dict(reasons),path=rounded,
                recent=list(reversed(recent)),stops=history[::-1],positions=sorted(positions,key=lambda x:-x[1]))

@lru_cache(maxsize=16)
def cached(items):
    p=dict(items)
    return simulate(tape(),signals(),*ordering(p['finance']),p)
def run(q=None):
    p=params(q or {},tape())
    return cached(tuple(sorted(p.items())))
def compare(q):
    p=params(q,tape())
    return dict(base=baseline(v2params(p)),current=run(p))
if __name__=='__main__':
    r=compare({})
    check=run(PLAIN)
    assert check['stats']['total']==r['base']['stats']['total']
    assert all(x[:6]==y for x,y in zip(check['path'],r['base']['path']))
    for a in [r['base'],r['current']]:print(a['stats'],a['years'],a['counts'])
    print('对照逐日一致',now())
