"""Fetch the public day bars of an explicit list. No secrets, no executable payloads."""
import sys, time, threading, csv, json, gzip, random, re, socket, http.client, ssl
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import date
from urllib.request import Request,urlopen
BASE=Path(__file__).resolve().parent
RAW=BASE/'raw'
LOCAL=threading.local()
PAUSE=threading.Event()
LIMIT=threading.Lock()
NEXT=0.
def pace():
    global NEXT
    with LIMIT:
        now=time.monotonic()
        NEXT=max(now,NEXT)
        delay=NEXT-now
        NEXT+=.105
    time.sleep(delay)
def get(code,end):
    if not re.fullmatch(r'(bj|sh|sz)[0-9]{6}',code):raise ValueError(code)
    path=f'/appstock/app/newfqkline/get?param={code},day,,{end},2000,'
    for n in range(4):
        if PAUSE.is_set():return None
        try:
            pace()
            if not hasattr(LOCAL,'c'):LOCAL.c=http.client.HTTPSConnection('web.ifzq.gtimg.cn',timeout=20)
            LOCAL.c.request('GET',path,headers={'Accept-Encoding':'gzip'})
            resp=LOCAL.c.getresponse()
            b=resp.read()
            if resp.status in [403,429]:
                PAUSE.set()
                raise RuntimeError(f'paused on HTTP {resp.status}')
            if resp.status!=200:raise ValueError(resp.status)
            if b.startswith(b'\x1f\x8b'):b=gzip.decompress(b)
            obj=json.loads(b)
            if not obj.get('data') and obj.get('code')==0:return []
            return obj['data'][code]['day']
        except Exception as e:
            if hasattr(LOCAL,'c'):
                LOCAL.c.close()
                del LOCAL.c
            if PAUSE.is_set() or n==3:print(code,str(e)[:120],flush=True); return None
            time.sleep(1.5*(n+1))
def job(row,folder,end):
    symbol=row['symbol']
    code=symbol[-2:].lower()+symbol[:6]
    file=folder/(symbol+'.json.gz')
    if file.exists():return 'cached'
    if PAUSE.is_set():return 'paused'
    data=get(code,end)
    if not data:return 'missing'
    if any(len(r)<9 or r[0]>end for r in data):return 'invalid'
    tmp=file.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=1,mtime=0))
    tmp.replace(file)
    return 'fetched'
def main(end='2026-12-16'):
    date.fromisoformat(end)
    folder=RAW/end
    folder.mkdir(parents=True,exist_ok=True)
    with (RAW/'universe.csv').open(encoding='utf-8-sig') as f:
        rows=[r for r in csv.DictReader(f) if (not r['delist_date'] or r['delist_date']>='20180914') and r['list_date']<=end.replace('-','') and r['curr_type']=='CNY']
    random.Random(864).shuffle(rows)
    rows.sort(key=lambda r: r['symbol'] not in ['600036.SH','000001.SZ','920819.BJ'])
    rows.insert(0,{'symbol':'000300.SH'})
    counter={}
    with ThreadPoolExecutor(5) as pool:
        pending={pool.submit(job,r,folder,end):r['symbol'] for r in rows}
        for i,f in enumerate(as_completed(pending),1):
            status=f.result()
            counter[status]=counter.get(status,0)+1
            if status in ('missing','invalid'):print(status,pending[f],flush=True)
            if i%200==0 or i==len(rows):print(time.strftime('%H:%M:%S'),i,len(rows),counter,flush=True)
    if PAUSE.is_set():raise SystemExit('服务限流，已保留缓存')
if __name__=='__main__':main(*sys.argv[1:])
