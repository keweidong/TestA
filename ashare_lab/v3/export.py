"""Save the default transaction ledger and stop register for independent review."""
from .settings import *
from .serve import ledger

def export():
    current=read(OUT/'presets.json')['20']['current']
    codes=read(DATA/'v2'/'models.json')['stocks']
    rows=[]
    for d,e,s,reason,ret,dd,wait,net in current['stops']:
        rows.append([d,e,codes[s][1],codes[s][2],reason,ret,dd,wait,net])
    df=pd.DataFrame(rows,columns=['触发日','执行日','代码','名称快照','止损类型','相对成本','相对高点','受阻次数','退出净回报'])
    df.to_csv(OUT/'stops.csv',encoding='utf-8-sig',index=False)
    trades=ledger({})
    (OUT/'trades.csv').write_bytes(trades)
    print('默认组合流水',trades.count(b'\n')-1,'止损事件',len(df))
if __name__=='__main__':export()
