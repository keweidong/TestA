from .core import *
TITLE='市场与情绪'
FIELDS=[
 ('market5','沪深 300 动量','沪深 300 价格指数近 5 日涨幅'),
 ('marketvol','大盘波动','沪深 300 近 20 个日收益的标准差'),
 ('breadth','市场宽度','当日有效个股日收益为正的比例'),
 ('mood5','宽度变化','当日上涨比例减最近 5 日平均上涨比例'),
 ('dispersion','收益分化','当日个股收益率的横截面标准差')]
def calculate(d):
    r=d['daily_ret']
    m=d['idx']
    b=market_mean(np.where(np.isfinite(r),(r>0).astype('float32'),np.float32(np.nan)))
    disp=np.sqrt(market_mean((r-market_mean(r))**2))
    return [broad(x,d) for x in (ret(m,5),rolling(ret(m,1),20,'std'),b,b-rolling(b,5),disp)]
