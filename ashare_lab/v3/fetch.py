"""Cache only public quarterly reports. Respect service throttling and resume missing pages."""
from common import RAW
import gzip,json,time,urllib.parse,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
import threading
from datetime import date

CACHE=RAW/'v3-finance'
COLS='SECUCODE,SECURITY_TYPE,REPORTDATE,NOTICE_DATE,UPDATE_DATE,EITIME,BASIC_EPS,TOTAL_OPERATE_INCOME,PARENT_NETPROFIT,WEIGHTAVG_ROE,YSTZ,SJLTZ,BPS,MGJYXJJE,XSMLL'
END='2026-09-30'
ROOT='https://datacenter-web.eastmoney.com/api/data/v1/get?'
running=threading.Event()
def fetch(day,page):
    file=CACHE/f'{day}-{page:02d}.json.gz'
    if file.exists():return json.loads(gzip.decompress(file.read_bytes()))
    args=dict(reportName='RPT_LICO_FN_CPD',columns=COLS,filter=f"""(SECURITY_TYPE_CODE in ("058001001","058001008","058001007"))(REPORTDATE='{day}')""",sortColumns='SECURITY_CODE',sortTypes=1,pageSize=500,pageNumber=page,source='WEB',client='WEB')
    u=ROOT+urllib.parse.urlencode(args,safe=',')
    for attempt in range(4):
        if running.is_set():raise RuntimeError('服务暂不可用，已停止抓取')
        try:
            time.sleep(.34+attempt*1.5)
            rq=urllib.request.Request(u,headers={'Referer':'https://data.eastmoney.com/','Accept-Encoding':'gzip','User-Agent':'Mozilla/5.0'})
            with urllib.request.urlopen(rq,timeout=20) as resp:raw=resp.read()
            if raw.startswith(b'\x1f\x8b'):raw=gzip.decompress(raw)
            result=json.loads(raw)['result']
            if not result or not result['data'] or not all(x['REPORTDATE'][:10]==day for x in result['data']):raise ValueError('返回数据不完整')
            tmp=file.with_suffix('.tmp')
            tmp.write_bytes(gzip.compress(json.dumps(result,ensure_ascii=False).encode('utf8'),mtime=0))
            tmp.replace(file)
            return result
        except urllib.error.HTTPError as e:
            if e.code in (403,429):running.set();raise
            if attempt==3:raise
        except (OSError,ValueError,KeyError):
            if attempt==3:raise

def read_period(d):
    head=fetch(d,1)
    rows=head['data'][:]
    for j in range(2,head['pages']+1):rows.extend(fetch(d,j)['data'])
    if len(rows)!=head['count'] or len({r['SECUCODE'] for r in rows})!=len(rows):
        raise ValueError(f'{d} 分页重复或缺行')
    return rows
def dates():
    return sorted([f'{yr}-{q}' for yr in range(2020,2027) for q in ['03-31','06-30','09-30','12-31'] if '2020-12-31'<=f'{yr}-{q}'<=END],reverse=True)
def main():
    CACHE.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for d,rows in zip(dates(),ex.map(read_period,dates())):
            print(d,len(rows),flush=True)
if __name__=='__main__':main()
