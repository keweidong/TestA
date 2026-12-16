import numpy as np
import pandas as pd

def lag(x,n):
    a=np.roll(x,n,axis=-1)
    if n>0:a[...,:n]=np.nan
    if n<0:a[...,n:]=np.nan
    return a

def rolling(x,n,mode='mean',minimum=None):
    a=np.atleast_2d(x)
    w=pd.DataFrame(a.T).rolling(n,min_periods=minimum or n)
    result=getattr(w,mode)().to_numpy(dtype=np.float32).T
    return result if x.ndim==2 else result[0]

def rank(x):
    return pd.DataFrame(x).rank(axis=0,pct=True,method='average').to_numpy(dtype=np.float32)

def broad(v,ctx):
    return np.broadcast_to(v,ctx['close_px'].shape)

def market_mean(x):
    ok=np.isfinite(x)
    return np.divide(np.nansum(x,axis=0,dtype=np.float64),ok.sum(0).clip(1)).astype('float32')

def ret(price,n):
    return np.divide(price,lag(price,n))-1
