from .core import *
TITLE='成交与流动性'
FIELDS=[
 ('log_volume_ratio','相对成交量','当日成交量 ÷ 此前 20 日均量，取自然对数'),
 ('turn5','换手强度','5 日平均换手率，单位为百分点，再取 ln(1+x)'),
 ('size20','成交规模','成交额单位为万元，20 日均值取 ln(1+x)'),
 ('impact','价格冲击','日涨跌幅绝对值 ÷ 当日成交额（万元），乘 100 万后 20 日均值取 ln(1+x)')]
def calculate(d):
    v=d['volume_lots']
    amount=d['amount_wan']
    return (np.log(v/lag(rolling(v,20),1)),np.log1p(rolling(np.maximum(0,d['turnover_pct']),5)),
            np.log1p(rolling(amount,20)),np.log1p(rolling(np.abs(d['daily_ret'])*1e6/np.maximum(1,amount),20)))
