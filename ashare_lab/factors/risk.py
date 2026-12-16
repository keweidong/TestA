from .core import *
TITLE='风险波动'
FIELDS=[
 ('vol20','20 日波动','20 个日收益的样本标准差'),
 ('down20','下行波动','20 日负收益平方均值开方，非负日计 0'),
 ('range5','平均振幅','近 5 日高低价差除以当日开盘价后取平均')]
def calculate(d):
    r=d['daily_ret']
    return rolling(r,20,'std'),np.sqrt(rolling(np.minimum(r,0)**2,20)),rolling((d['high_px']-d['low_px'])/d['open_px'],5)
