"""Predefined joint success criterion, applied before inspecting V4 portfolio paths."""
from .settings import PLAN,dump,digest,now,OUT,read
RULE=dict(subject='首个信号收盘起连续运行，不在窗口内重置持仓',
          require='扣费净收益严格高于普通50，且区间内最大回撤绝对值严格更小',
          minN=PLAN['regimeMin'],threshold=.5,primaryLength=63,
          groups=['完整半年','上行','震荡','下行','常态波动','高波动'],
          rule='完整半年和63日各趋势及波动边际组均超过半数双优，缺样本不判通过',
          diagnostics='126和242日窗口、趋势×波动、起点顺移0至4日、双边各增加10基点')
def register():
    dest=OUT/'criteria.json'
    if dest.exists():assert read(dest)['rule']==RULE
    else:dump(dest,dict(rule=RULE,sha=digest(RULE),locked=now()))
    return read(dest)

def verdict(buckets):
    req=RULE['groups']
    byname={b['key']:b for b in buckets}
    valid=[byname[name] for name in req]
    short=[b['key'] for b in valid if b['n']<RULE['minN']]
    fail=[b['key'] for b in valid if b['n']>=RULE['minN'] and b['both']<=RULE['threshold']]
    return dict(passed=not short and not fail,fail=fail,short=short,rows=valid)
if __name__=='__main__':print(register())
