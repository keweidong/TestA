from .core import *
TITLE='日内价格'
FIELDS=[
 ('day_ret','日内涨幅','当日收盘价 ÷ 开盘价 − 1'),
 ('location','收盘位置','收盘价在当日最低与最高价之间的位置，一字线取 0.5'),
 ('gap','隔夜跳空','使用当日除权参考口径计算开盘跳空幅度')]
def calculate(d):
    c,o,h,l=(d[k] for k in ('close_px','open_px','high_px','low_px'))
    pos=np.divide(c-l,h-l,out=np.full_like(c,.5),where=h>l)
    return c/o-1,pos,(1+d['daily_ret'])*o/c-1
