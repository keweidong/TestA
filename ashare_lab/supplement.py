"""Add missing securities and new dates using public market data. Cached, modest concurrency."""
import csv,sys,subprocess,shutil,threading,time,gzip,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'raw'
BASE="https://money-tree.eyunzhu.com/"
STOP=threading.Event()
def fetch(task):
    kind,key=task
    folder=RAW/kind
    folder.mkdir(exist_ok=True)
    dest=folder/(key+".csv.gz")
    if dest.exists() or STOP.is_set():return
    assert re.fullmatch(r'\d{6}\.(SH|SZ|BJ)|\d{8}',key)
    url=f'{BASE}daily_kline/{kind}/{key}.csv'
    for delay in [3,10,30]:
        if STOP.is_set():return
        time.sleep(delay)
        part=dest.with_suffix(".tmp")
        r=subprocess.run(['curl.exe','-sLS','--compressed','--max-time','55','-w','%{http_code}','-o',str(part),url],capture_output=True)
        if r.stdout==b'404':
            print('not_found',key,flush=True)
            return
        if r.stdout==b'429' and delay<30:
            time.sleep(60)
            continue
        if r.stdout in (b'429',b'403'):
            STOP.set()
            print('rate limit or denied; pausing',key,r.stdout,flush=True)
            return
        if r.returncode==0 and r.stdout==b'200':
            data=part.read_bytes()
            lines=data.splitlines()
            if len(lines)>1 and lines[0].startswith(b'symbol,trade_date') and ((kind=='hfq' and lines[1].startswith(key.encode()+b',')) or (kind=='date' and lines[1].split(b',')[1]==key.encode())):
                tmp=dest.with_suffix('.pending')
                tmp.write_bytes(gzip.compress(data,compresslevel=3,mtime=0))
                tmp.replace(dest)
                part.unlink()
                return
    print("failed",key,r.stdout,flush=True)
def process(work):
    with ThreadPoolExecutor(1) as pool:
        for i,_ in enumerate(pool.map(fetch,work),1):
            if i%25==0 or i==len(work):print(i,'/',len(work),time.strftime('%H:%M:%S'),flush=True)
def dates(after,until):
    day=date.fromisoformat(after)
    while day<date.fromisoformat(until):
        day+=timedelta(days=1)
        if day.weekday()<5: yield ('date',day.strftime('%Y%m%d'))
if __name__=='__main__':
    if sys.argv[1]=='bj':
        with (RAW/'universe.csv').open(encoding='utf-8-sig') as f:
            process([('hfq',r['symbol']) for r in csv.DictReader(f) if r['exchange']=='BJ'])
    elif sys.argv[1]=='dates':
        process(list(dates(*sys.argv[2:])))
    elif sys.argv[1]=='missing':
        process([('hfq',s) for s in (RAW/'missing.txt').read_text().splitlines() if s])
