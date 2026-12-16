"""Read the regular radar's current cache, and append actual dated predictions only."""
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import json,csv,os,sys,tempfile
from io import StringIO

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from engine import INDEX,SECTORS,analyze
from sources import SINA,download
from forecast import report
from v2.model import references,forecast,settle,HORIZONS,FACTORS,CALL,WEIGHTS

CST=timezone(timedelta(hours=8))
LIVE=HERE/'data'
def get_json(file,default=None):
    if not file.exists() and default is not None:return default
    return json.loads(file.read_text(encoding='utf-8-sig'))

def save(file,text):
    file.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile('w',dir=file.parent,delete=False,encoding='utf-8',newline='') as f:
        f.write(text)
    os.replace(f.name,file)

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def volumes_for(code,market,day):
    cache=LIVE/(code+'.json')
    seen=get_json(cache,{})
    if day not in seen:
        baseline=ROOT/'backtest'/'data'/(code+'.csv')
        if baseline.exists():
            with baseline.open(encoding='utf-8-sig',newline='') as f:
                snapshot={r['day']:[float(r['close']),float(r['volume'])] for r in csv.DictReader(f) if r['day']<=day}
            if day in snapshot:seen=snapshot
    if day not in seen:
        # The v1 collector only retains closes. Retrieve volume just for selected ETFs.
        raw=download(SINA.format(code))
        quotes=json.loads(raw)
        seen={r['day']:[float(r['close']),float(r['volume'])] for r in quotes if r['day']<=day}
    used=sorted(d for d in market[INDEX]['prices'] if d<=day)[-21:]
    if len(used)<21 or any(t not in seen or seen[t][0]!=market[code]['prices'][t] for t in used):
        raise ValueError('成交量来源与初版价格未能逐日对齐')
    save(cache,encode({d:seen[d] for d in used}))
    return {d:seen[d][1] for d in used}

def record(rows,ledger,now,market):
    today=now.date().isoformat()
    known={(r['day'],r['sector']) for r in ledger}
    for r in rows:
        event=r.get('event')
        if not event or (today,r['sector']) in known or not any(a['side'] for a in event['calls'].values()):continue
        if event['day']!=today:raise ValueError("只允许留存当天观测")
        ledger.append(dict(event,observed_at=now.isoformat(timespec='seconds')))
        known.add((today,r['sector']))
    if not market[INDEX]['error']:
        days=sorted(t for t in market[INDEX]['prices'] if t<=today)
        for e in ledger:
            if not market[e['code']]['error']:
                settle(e,days,market[e['code']]['prices'])

def export(ledger):
    f=StringIO()
    w=csv.writer(f)
    w.writerow(['首次记录','判断日','板块','ETF','周期','初版自动方向','二版方向','二版分数','起点','到期日','到期收盘','实际涨跌幅(%)','二版命中','主文件ID',*FACTORS])
    for e in ledger:
        for k,a in e['calls'].items():
            w.writerow([e['observed_at'],e['day'],e['sector'],e['code'],k,CALL[e['v1']],a['call'],a['score'],e['base'],
                        a.get('end',''),a.get('last',''),a.get('actual',''),'是' if a.get('hit') else ('否' if a.get('hit') is False else ''),
                        e['anchor'],*e['values']])
    return '\ufeff'+f.getvalue()

def snapshot(now,archive,market,feeds,reviews,ledger):
    day=now.date().isoformat()
    origin=(now.date()-timedelta(days=89)).isoformat()
    docs=[analyze(p,now.date(),{}) for p in archive.values() if origin<=p['date']<=day]
    rows,warning=report(docs,market,feeds,now)
    available=min((d['date'] for d in docs),default=day)
    result=[]
    for r in rows:
        s=r['sector']
        code=r['code']
        refs=references(docs,s)
        recent=[p for p in refs if (now.date()-date.fromisoformat(p['date'])).days<14]
        item=dict(sector=s,code=code,base=r['close'],bias=r['bias'],v1=r['direction'],reason=r['reason'],
                  score=r['score'],refs=recent,error='',event=None)
        # Display checked interpretations separately. Only rule-generated hits enter the model.
        manual=[]
        for d in docs:
            if d['age']<14 and d['id'] in reviews:
                manual.extend(references([analyze(archive[d['id']],now.date(),reviews)],s))
        item['manual']=manual
        if r['direction']:
            try:
                volume=volumes_for(code,market,day)
                e=forecast(day,s,code,r['direction'],[p for p in recent if p['score']],refs,
                           archive,available,market[code]['prices'],market[INDEX]['prices'],volume)
                e.update(v1reason=r['reason'],v1score=r['score'],volume_url=SINA.format(code))
                item['event']=e
            except (ValueError,KeyError,RuntimeError,OSError,IndexError,TypeError) as exc:
                item['error']=str(exc)
        result.append(item)
    record(result,ledger,now,market)
    return dict(now=now.isoformat(timespec='seconds'),rows=result,warning=warning,ledger=ledger[::-1])

def render(history,today):
    info=dict(hist=history,today=today,weights=WEIGHTS,factors=FACTORS)
    raw=encode(info).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    template=(HERE/'page.html').read_text(encoding='utf-8')
    assert template.count('%%PAYLOAD%%')==1
    for initial,filename in [('today','index.html'),('compare','report.html'),('chains','chains.html')]:
        save(HERE/filename,template.replace('%%START%%',initial).replace('%%PAYLOAD%%',raw))

def refresh(now,archive,market,feeds,reviews):
    ledger=get_json(LIVE/'ledger.json',[])
    today=snapshot(now,archive,market,feeds,reviews,ledger)
    history=get_json(HERE/'results'/'history.json')
    render(history,today)
    save(LIVE/'ledger.json',encode(ledger))
    save(LIVE/'current.json',encode(today))
    save(HERE/'跟踪记录.csv',export(ledger))
    print(f"V2 {today['now']} 有效候选 {sum(bool(r['event']) for r in today['rows'])} 个，留存 {len(ledger)} 条",flush=True)
    errors=[r['sector']+' '+r['error'] for r in today['rows'] if r['error']]
    if errors:print('，'.join(errors))
    return int(bool(errors))

def main():
    if '--pages' in sys.argv:
        render(get_json(HERE/'results'/'history.json'),get_json(LIVE/'current.json'))
        return 0
    from radar import load_reviews
    a=get_json(ROOT/'data'/'policies.json')
    return refresh(datetime.now(CST),a,get_json(ROOT/'data'/'quotes.json'),get_json(ROOT/'data'/'sources.json'),load_reviews(a))

if __name__=='__main__':sys.exit(main())
