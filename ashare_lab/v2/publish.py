"""Build a single offline snapshot. Dynamic APIs are optional for exploration."""
from .common2 import *
from .tape import tape
from functools import lru_cache
@lru_cache(maxsize=6)
def rankings(date):
    t=tape()
    index=t.date.index(date)
    tid=index+t.offset
    with connect(FORECASTS,True) as db:
        r=db.execute('select sid,pos,pbeat,pup,r5,vol20,return5,beat from rankings where tid=? order by pos',[tid]).fetchall()
    with connect(DB,True) as db:
        px=dict(db.execute('select sid,close_px from bars where tid=?',[tid]).fetchall())
    return [[s,k,num(a),num(b),num(c),num(v),num(px[s],2),num(f),h] for s,k,a,b,c,v,f,h in r]

def history(sid,date):
    t=tape()
    tid=t.date.index(date)+t.offset
    if sid<0 or sid>=t.op.shape[1]:raise ValueError()
    with connect(FORECASTS,True) as c:
        rows=c.execute('''select tid,pos,pbeat,pup from rankings where sid=? and tid<=? order by tid desc limit 60''',[sid,tid]).fetchall()
    with connect(DB,True) as c:
        x=c.execute('select * exclude(sid,tid) from factors where sid=? and tid=?',[sid,tid])
        vals=x.fetchone()
        if not vals:raise ValueError()
        features={col[0]:num(a) for col,a in zip(x.description,vals)}
    return dict(values=features,series=[[t.date[i-t.offset],k,num(a),num(b)] for i,k,a,b in reversed(rows)])

def snapshot(allow_pending=False):
    m=read(OUT/'models.json')
    e=read(OUT/'effect.json')
    b=read(OUT/'presets.json')
    check=read(OUT/'comparison.json')
    if check['created']!=m['created']:raise RuntimeError('请重新运行 python -m v2.checks')
    a=read(OUT/'ablation.json') if (OUT/'ablation.json').exists() else {}
    if a.get('created')!=m['created']:
        if not allow_pending:raise RuntimeError('逐项删除实验未就绪，请执行 python -m v2.ablation')
        a={'results':None}
    if not m['created']==e['created']==b['created']==tape().created:raise RuntimeError('结果版本不一致')
    last=m['daily'][-1]
    ranks=rankings(last['d'])
    assert len(ranks)==last['n']
    return dict(**m,effect=e,presets=b['results'],drop=a['results'],ranks=ranks,comparison=check)

def publish(pending=False):
    assets=lambda f:(WEB/f).read_text(encoding='utf8')
    doc=assets('index.html').replace('/*CSS*/',assets('style.css'))
    for k in ('core','market','ranks','factors','strategy'):
        doc=doc.replace('/*'+k+'*/',assets(k+'.js'))
    payload=json.dumps(snapshot(pending),separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')
    tmp=ROOT/'v2.next.html'
    tmp.write_text(doc.replace('/*PAYLOAD*/',payload),encoding='utf8')
    tmp.replace(ROOT/'v2.html')
    print('已发布',ROOT/'v2.html',now(),flush=True)
if __name__=='__main__':
    import sys
    publish('--pending' in sys.argv)
