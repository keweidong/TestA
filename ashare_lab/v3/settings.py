"""Third edition default experiment. Fixed before observing the portfolio comparisons."""
from common import DB,DATA,ROOT,RAW,REPORT,connect,add_table,dump,now,np,pd,json,Path
from v2.common2 import num,read,FORECASTS,edges,corr
from v2.engine import CAPITAL
from v2.tape import tape

OUT=DATA/'v3'
WEB=ROOT/'v3'/'web'
FLD=['roe','sales_yoy','profit_yoy','margin','cash_equity','gross']
NAMES=['年化加权 ROE','营收同比','归母利润同比','归母净利率','年化经营现金流 / 净资产','销售毛利率']
AGE_LIMIT=550
DEFAULT=dict(size=20,step=5,fee=3,slip=5,sell=5,
             retain=5,rotate=25,band=20,risk=1,target_vol=16,bear=60,
             hard=8,trail=12,cool=10,finance=20)
PLAIN=dict(retain=1,rotate=100,band=0,risk=0,hard=0,trail=0,finance=0)
PRESETS=[10,20,50,100]
FIELDS=dict(zip(FLD,NAMES))
def params(q,t):
    p=dict(DEFAULT,start=t.date[0],end=t.date[-1])
    if not set(q)<=set(p):raise ValueError('不支持该参数')
    for k,v in q.items():
        if k in ('start','end'):p[k]=v
        elif k in ('fee','slip','sell','hard','trail'):p[k]=float(v)
        elif float(v).is_integer():p[k]=int(v)
        else:raise ValueError(k)
    if p['size'] not in PRESETS or p['step'] not in (1,5,10,20):raise ValueError('持仓数或调仓周期无效')
    checks={'fee':(0,100),'sell':(0,100),'slip':(0,100),'retain':(1,20),'rotate':(5,100),
            'band':(0,50),'risk':(0,1),'target_vol':(5,60),'bear':(0,100),'hard':(0,50),
            'trail':(0,60),'cool':(0,60),'finance':(0,100)}
    for k,(lo,hi) in checks.items():
        if not lo<=p[k]<=hi:raise ValueError('参数越界 '+k)
    if p['start'] not in t.date or p['end'] not in t.date or p['start']>=p['end']:raise ValueError('日期区间无效')
    return p
def v2params(p):
    return {k:p[k] for k in ('size','step','fee','slip','sell','start','end')}
