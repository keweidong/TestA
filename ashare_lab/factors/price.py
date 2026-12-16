from .core import *
TITLE='价格趋势'
FIELDS=[
 ('r1','1 日涨幅','复权收盘价相对前一日的变化率'),
 ('r5','5 日动量','复权收盘价相对 5 日前的变化率'),
 ('r20','20 日动量','复权收盘价相对 20 日前的变化率'),
 ('draw20','距 20 日高点','复权收盘价 ÷ 近 20 日最高复权收盘价 − 1')]
def calculate(d):
    p=d['adj_close']
    return d['daily_ret'],ret(p,5),ret(p,20),p/rolling(p,20,'max')-1
