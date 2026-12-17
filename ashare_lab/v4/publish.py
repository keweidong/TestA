"""Bundle public research results and clean, reproducible account examples only."""
from .settings import *
from .market import Market
from .paper import Accounts
import tempfile

def payload():
    d=read(OUT/'results.json');walk=read(OUT/'walk.json')
    assert d['walkDate']==walk['created'] and d['plan']==lock()
    with tempfile.TemporaryDirectory() as folder:
        accounts=Accounts(Market(),Path(folder)/'examples.db')
        demo={key:accounts.state(key) for key in ['demo','forward']}
    checks=read(OUT/'checks.json')
    assert checks['source']==d['created']
    return dict(d,meta=[],walk={k:v for k,v in walk.items() if k!='folds'},universe=read(OUT/'universe.json'),checks=checks,paper=demo)
def publish():
    old=ROOT/'v2/web'
    def asset(file):return (WEB/file).read_text(encoding='utf8')
    util=(old/'core.js').read_text(encoding='utf8').partition('function guide(){')[0]
    assert 'function plot(' in util
    scripts=[util]+[asset(k+'.js') for k in ['core','overview','windows','paper']]
    html=asset('index.html').replace('/*CSS*/',(old/'style.css').read_text(encoding='utf8')+'\n'+asset('style.css'))
    html=html.replace('/*CODE*/','\n'.join(scripts))
    content=json.dumps(payload(),ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    tmp=ROOT/'v4.next.html'
    tmp.write_text(html.replace('/*DATA*/',content),encoding='utf8')
    tmp.replace(ROOT/'v4.html')
    print('第四版已发布',now())
if __name__=='__main__':publish()
