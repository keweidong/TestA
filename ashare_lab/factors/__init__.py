"""Each feature module sees only the input panel. No target columns are passed in."""
from . import price,risk,activity,intraday,market,relative,corporate
from .core import *
MODULES=[price,risk,activity,intraday,market,relative,corporate]
BASE=['r1','r5','r20','vol20','log_volume_ratio']

def compute(uni,cal,a):
    p=a['adj_close']
    fail=a['uncertain'].astype('float32')
    r=ret(p,1)
    r[a['uncertain']]=np.nan
    board=(uni.exchange+'-'+uni.market).to_numpy(str)
    ctx=dict(**a,daily_ret=r,idx=cal.index_close.to_numpy(dtype='float32'),board=board)
    usable=rolling(np.isfinite(r).astype('float32'),20,'sum')==20
    x={};meta=[]
    for m in MODULES:
        key=m.__name__.split('.')[-1]
        values=m.calculate(ctx)
        for (col,title,desc),v in zip(m.FIELDS,values,strict=True):
            if col in x or v.shape!=p.shape:raise ValueError(col)
            x[col]=v.astype('float32',copy=False)
            meta.append(dict(module=key,category=m.TITLE,feature=col,title=title,formula=desc,baseline=col in BASE))
        print("因子模块",m.TITLE,len(values),flush=True)
    x['r20'][~usable]=np.nan
    # t+5 指市场的第五个交易日，不将停牌后复牌日提前。未到期和无可用终价的样本绝不当负例。
    f=lag(p,-5)/p-1
    f[lag(rolling(fail,5,'sum'),-5)>0]=np.nan
    y=np.where(np.isfinite(f),f>0,np.nan).astype('float32')
    return x,{'return5':f,'up5':y},meta
