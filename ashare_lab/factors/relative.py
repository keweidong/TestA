from .core import *
TITLE='市场排名与板块'
FIELDS=[
 ('rank5','市场动量分位','当日横截面 5 日涨幅的百分位，排除缺数据的股票'),
 ('rankturn','市场换手分位','当日可得换手率的横截面百分位'),
 ('peer5','板块相对强度','个股 5 日涨幅减同交易板块其他股票的等权平均涨幅'),
 ('peerbreadth','板块上涨占比','按沪主板、深主板、创业板、科创板、北交所分别计算当日上涨比例')]
def calculate(d):
    r=d['daily_ret']
    r5=ret(d['adj_close'],5)
    r5[rolling(d['uncertain'].astype('float32'),5,'sum')>0]=np.nan
    rel=np.full_like(r,np.nan)
    pct=np.full_like(r,np.nan)
    for b in np.unique(d['board']):
        at=d['board']==b
        s=r5[at]
        cnt=np.isfinite(s).sum(axis=0)
        peers=(np.nansum(s,axis=0,dtype='float64')-s)/(cnt-1).clip(1)
        rel[at]=np.where(cnt>1,s-peers,0)
        cur=r[at]
        pct[at]=market_mean(np.where(np.isfinite(cur),(cur>0).astype('float32'),np.float32(np.nan)))
    return rank(r5),rank(d['turnover_pct']),rel,pct
