"""Keep each component configuration comparable at every supported portfolio size."""
from .settings import *
from .engine import run
from .compare import specs

def build():
    market=read(OUT/'presets.json')
    rows=[];extras={}
    default=read(OUT/'cases.json')
    for n in PRESETS:
        b=market[str(n)]['base']
        detail={}
        for key,title,_,opts in specs():
            target=default[key] if n==20 else market[str(n)]['current'] if key=='full' else run(dict(opts,size=n))
            if key=='base':
                assert [z[:6] for z in target['path']]==b['path']
            rows.append(dict(case=key,title=title,**target['config'],**target['stats'],
                        diff=num(target['stats']['total']-b['stats']['total']),dd_improvement=num(target['stats']['dd']-b['stats']['dd'])))
            if n!=20 and key!='full':detail[key]=target
        if detail:extras[str(n)]=detail
        print('规模',n,'模块对照完成',now(),flush=True)
    pd.DataFrame(rows).to_csv(OUT/'module_grid.csv',index=False,encoding='utf-8-sig')
    dump(OUT/'grid.json',dict(data=read(OUT/'finance.json')['created'],more=extras))
if __name__=='__main__':build()
