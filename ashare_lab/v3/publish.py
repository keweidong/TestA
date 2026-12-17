"""Offline app assembly. V2 chart and layout helpers are reused without changing v2."""
from .settings import *
from .finance import DB3
from .signals import signals,ordering
from functools import lru_cache

@lru_cache(maxsize=6)
def sheet(day,weight=20):
    if not isinstance(weight,int) or not 0<=weight<=100:raise ValueError('财务权重')
    t=tape();i=t.date.index(day)
    a=signals()
    r=ordering(weight)[0][i]
    ids=np.flatnonzero(r>0)
    ids=ids[np.argsort(r[ids])]
    with connect(DB3,True) as c:
        raw=c.execute('select sid,period,notice,effective,revised,entered,'+','.join(FLD)+' from factors where tid=?',[int(t.offset+i)]).fetchall()
    obj={s:[*[str(d)[:10] if d else None for d in data[:5]],*[num(v,6) for v in data[5:]]] for s,*data in raw}
    return [[int(s),int(a.pos[i,s]),int(r[s]),num(a.beat[i,s]),num(a.quality[i,s]) if a.cov[i,s] else None,
             *obj[int(s)]] for s in ids]

def payload():
    t=tape()
    m=read(DATA/'v2'/'models.json')
    fi=read(OUT/'finance.json');comparison=read(OUT/'comparison.json')
    di=read(OUT/'diagnostics.json');sch=read(OUT/'start_dates.json')
    assert fi['source']==m['created']==t.created and fi['created']==comparison['data']==sch['data']==di['data']
    index=signals().index
    daily=[dict(d=d,ix=num(row[0],2),ma=num(row[1],3),rv=num(row[2])) for d,row in zip(t.date,index)]
    presets=read(OUT/'presets.json');cases=read(OUT/'cases.json')
    grid=read(OUT/'grid.json')
    assert grid['data']==fi['created']
    assert all(v['config']==params(comparison['book'][k]['changes'],t) for k,v in cases.items())
    return dict(daily=daily,meta=[],folds=m['folds'],stocks=m['stocks'],fi=fi,comp=comparison,
                presets=presets,cases=cases,more=grid['more'],tests=sch['rows'],effect=di['periods'],ranks=sheet(t.date[-1],DEFAULT['finance']))

def publish():
    style=ROOT/'v2/web'
    def asset(file):return (WEB/file).read_text(encoding='utf8')
    util=(style/'core.js').read_text(encoding='utf8').partition('function guide(){')[0]
    assert 'function plot(' in util and 'function start(' not in util
    scripts=[util]+[asset(k+'.js') for k in ['core','overview','experiment','fundamentals','validation']]
    html=asset('index.html').replace('/*CSS*/',(style/'style.css').read_text(encoding='utf8')+'\n'+asset('style.css'))
    html=html.replace('/*CODE*/','\n'.join(scripts))
    content=json.dumps(payload(),ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    tmp=ROOT/'v3.next.html'
    tmp.write_text(html.replace('/*DATA*/',content),encoding='utf8')
    tmp.replace(ROOT/'v3.html')
    print('第三版已发布',now())
if __name__=='__main__':publish()
