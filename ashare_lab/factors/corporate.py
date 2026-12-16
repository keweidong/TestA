from .core import *
TITLE='分红与公司事件'
FIELDS=[
 ('cash120','近期派息强度','120 个交易日内已实施的每股现金额占各自前收盘价比例之和，上市不足时用已有天数'),
 ('ex20','近期除息','最近 20 个交易日是否出现已识别的现金分红除息')]
def calculate(d):
    x=d['event_yield']
    return rolling(x,120,'sum',1),(rolling(x,20,'sum',1)>0).astype('float32')
