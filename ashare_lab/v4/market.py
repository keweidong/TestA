"""One matching engine for the control, the buffered variant and local paper accounts."""
from .settings import *
from v3.engine import simulate
from v3.signals import pick
from types import SimpleNamespace

def extensions():
    return sorted(FORWARD.glob('????-??-??.npz'))

class Market:
    def __init__(self,forward=False):
        m=read(TAPE/'metadata.json')
        self.date=m['days'][m['offset']:]
        self.stocks=m['stocks']
        self.lot=load_array(TAPE,'lot')
        add={k:[] for k in LIVE_KEYS}
        for file in extensions() if forward else []:
            with np.load(file,allow_pickle=False) as z:
                if str(z['after'])!=self.date[-1] or str(z['days'][-1])!=file.stem:raise ValueError('新增行情不连续')
                self.date+=z['days'].tolist()
                for k in LIVE_KEYS:add[k].append(z[k])
        assert self.date==sorted(set(self.date))
        for k in LIVE_KEYS:
            x=load_array(TAPE,k)
            if add[k]:x=np.concatenate([x,*add[k]])
            if k in ('op','close'):x=x.astype('float64',copy=False)
            setattr(self,k,x)
        self.bench=self.index[:,0]
        self.top=np.full((len(self.date),100),-1,'int32')
        for i,row in enumerate(self.rank):
            ids=np.flatnonzero((row>0)&(row<=100))
            self.top[i,row[ids]-1]=ids
        assert np.all(self.top>=0)

def execute(t,p=POLICY,beg=0,end=None,capital=None):
    if end is None:end=len(t.date)-1
    if not 0<=beg<=end<len(t.date):raise ValueError('回放区间越界')
    # v3.simulate does not consult vol or index when risk is off.
    opt=dict(p,start=t.date[beg],end=t.date[end],fee=p['buyBps'],sell=p['sellBps']-p['buyBps'],
             slip=0,risk=0,hard=0,trail=0,finance=0)
    aux=SimpleNamespace(index=t.bench,vol=t.bench)
    return simulate(t,aux,t.rank,t.top,opt,capital=p['capital'] if capital is None else capital,account={})

def snapshot(t,beg,end,capital):
    a=execute(t,POLICY,beg,end,capital)
    book=a['book'];rank=t.rank[end];last=t.close[end];pending=a['pending']
    wealth=a['path'][-1][1]*capital
    step=POLICY['step']
    due=(end-beg)%step==0
    chosen=pick(book.keys(),rank,t.top[end],set(),POLICY)[0] if due else []
    plan=[];positions=[]
    for s in list(book)+[s for s in chosen if s not in book]:
        s=int(s)
        info=dict(code=t.stocks[s][0],name=t.stocks[s][1],rank=int(rank[s]) or None,prob=num(t.prob[end,s]))
        amount=0.
        if s in book:
            q,cost,high,start=book[s]
            mu=t.mult[end,s]
            if not np.isfinite(mu):
                rates=t.mult[start:end+1,s]
                mu=rates[np.isfinite(rates)][-1]
            amount=q*last[s]
            positions.append(dict(info,entry=t.date[start],qty=num(q*mu,2),basis=num(cost/mu,4),
                price=num(last[s]/mu,2),value=num(amount,2),weight=num(amount/wealth),
                pnl=num(amount-cost*q,2),ret=num(last[s]/cost-1),stale=bool(t.state[end,s] in (3,4)),pending=s in pending))
        if due:
            target=wealth/POLICY['size'] if s in chosen else 0.
            action=('移出' if not target else '新入选' if s not in book else
                    '拟减仓' if amount>target*1.2 else '拟加仓' if amount<target*.8 else '保留')
            plan.append(dict(info,action=action,target=num(target,2),value=num(amount,2)))
        elif s in pending:
            plan.append(dict(info,action='重试卖出',target=num(max(0,amount-pending[s][1]*last[s]),2),value=num(amount,2)))
    path=[[d,num(nav,9),num(ix,9),num(dd),num(exp),n,num(turn),num(fee,2)] for d,nav,ix,dd,exp,n,_,turn,fee,_ in a['path']]
    records=[[d,e,*t.stocks[s][:2],*row] for d,e,s,*row in a['orders']]
    return dict(start=t.date[beg],asof=t.date[end],capital=capital,wealth=num(wealth,2),cash=num(a['cash'],2),
                fees=num(a['fees'],2),rounds=len(a['rounds']),pending=len(pending),until=(-(end-beg))%step,
                path=path,positions=sorted(positions,key=lambda r:-r['value']),orders=records,
                plan=sorted(plan,key=lambda r:(r['action']=='保留',r['rank'] or 99999)))
