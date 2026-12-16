from common import DATA,DB,ROOT,connect,dump,add_table,now,np,pd,Path,json

OUT=DATA/'v2'
WEB=ROOT/'v2'/'web'
FORECASTS=OUT/'forecasts.duckdb'
PERIOD=5
FIRST_YEAR=2023

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def num(x,dec=7):
    return round(float(x),dec) if x is not None and np.isfinite(x) else None

def edges(t):
    return np.r_[0,np.flatnonzero(np.diff(t))+1,len(t)]

def corr(x,y):
    x=np.asarray(x,dtype='float64')
    y=np.asarray(y,dtype='float64')
    x=x-x.mean(axis=0)
    y=y-y.mean()
    den=np.sqrt((x*x).sum(axis=0)*(y@y))
    return np.divide(x.T@y,den,out=np.full_like(den,np.nan),where=den>1e-16)

def partition(tid,year,dates,known):
    # Training outcomes must be observable before calibration starts.
    a,b,c=np.searchsorted(dates,np.array([f'{y}-01-01' for y in (year-1,year,year+1)],'datetime64[D]'))
    tr=(tid+PERIOD<a)&known
    ca=(tid>=a)&(tid+PERIOD<b)&known
    te=(tid>=b)&(tid<c)
    return tr,ca,te

def by_quintile(score,values):
    """Five means, highest first. Boundary ties split proportionally, not by outcome."""
    s=np.argsort(-score,kind='stable')
    vals=np.asarray(values)[s].astype(float)
    z=score[s]
    if np.any(z[1:]==z[:-1]):
        ix=np.r_[0,np.flatnonzero(z[1:]!=z[:-1])+1,len(z)]
        vals=np.repeat(np.add.reduceat(vals,ix[:-1],axis=0)/np.diff(ix).reshape((-1,)+(1,)*(vals.ndim-1)),np.diff(ix),axis=0)
    return np.array([v.mean(axis=0) for v in np.array_split(vals,5)])
