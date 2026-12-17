"""Read-only historical extension, limited to the first date of the existing database."""
from common import *
from ingest import universe,readfile
from fetch import get,PAUSE
import concurrent.futures as cf
import time,gzip,random

EARLY='2018-09-13'
CACHE=RAW/'v4-history'
def one(code):
    path=CACHE/(code+'.json.gz')
    if path.exists():return 'cached'
    if PAUSE.is_set():return 'paused'
    data=get(code[-2:].lower()+code[:6],EARLY)
    if data is None:return 'error'
    if not data:return 'empty'
    if any(len(a)<9 or a[0]>EARLY for a in data):return 'bad'
    tmp=path.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(json.dumps(data,ensure_ascii=False,separators=(',',':')).encode('utf8'),compresslevel=2,mtime=0))
    tmp.replace(path)
    return 'ok'
def codes():
    head=readfile(CACHE/'000300.SH.json.gz')
    u=universe()
    use=(u.exchange!='BJ') & (u.list_date<=EARLY) & (u.delist_date.isna()|(u.delist_date>=head[0][0]))
    return u.loc[use,'symbol'].tolist()
def main():
    CACHE.mkdir(exist_ok=True,parents=True)
    print(one('000300.SH'),now(),flush=True)
    todo=codes()
    random.Random(406).shuffle(todo)
    print('计划',len(todo),now(),flush=True)
    import collections
    status=collections.Counter()
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        futures={pool.submit(one,code):code for code in todo}
        for i,f in enumerate(cf.as_completed(futures),1):
            tag=f.result();status[tag]+=1
            if tag in ('empty','error','bad'):print(futures[f],tag,flush=True)
            if i%200==0 or i==len(todo):print(now(),i,status,flush=True)
    if PAUSE.is_set():raise SystemExit('服务暂停，已保留缓存')
if __name__=='__main__':main()
