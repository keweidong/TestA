"""Read-only experiment runner on the loopback interface. No broker endpoints."""
from .settings import *
from .publish import sheet
from .engine import compare,simulate,signals,ordering
from v2 import serve as previous
import webbrowser,argparse,threading,io,csv,traceback,sys
from urllib.parse import parse_qs,urlparse
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
from server import json_response
import server

LOCK=threading.BoundedSemaphore(2)
def ledger(q):
    p=params(q,tape())
    records=simulate(tape(),signals(),*ordering(p['finance']),p,True)
    names=read(DATA/'v2'/'models.json')['stocks']
    buf=io.StringIO(newline='')
    wr=csv.writer(buf)
    wr.writerow(['信号日','执行日','代码','名称快照','方向','原因','结果','开盘价','成交额或核销额','成本','股数','信号日综合排名'])
    for d,e,s,*r in records:
        name=names[s][2]
        if name and name[0] in '=+-@':name="'"+name
        wr.writerow([d,e,names[s][1],name,*r])
    return buf.getvalue().encode('utf-8-sig')

class Site(previous.API):
    def do_GET(self):
        if not self.hostok():return self.send_error(403)
        url=urlparse(self.path)
        if url.path in ('/','/index.html','/v3.html'):
            return self.respond(200,(ROOT/'v3.html').read_bytes(),'text/html')
        if not url.path.startswith('/v3/'):return super().do_GET()
        if len(url.query)>720:return self.send_error(400)
        try:
            args={k:v[0] for k,v in parse_qs(url.query,strict_parsing=True).items()}
            if url.path=='/v3/status':return self.respond(200,json_response(dict(app='ashare-v3',end=tape().date[-1])))
            with LOCK:
                if url.path=='/v3/finance':
                    return self.respond(200,json_response(sheet(args['date'],int(args['weight']))))
                if url.path=='/v3/run':
                    return self.respond(200,json_response(compare(args)))
                if url.path=='/v3/trades.csv':
                    body=ledger(args)
                    self.send_response(200)
                    self.send_header('Content-Disposition','attachment; filename="v3-trades.csv"')
                    self.send_header('Content-Type','text/csv; charset=utf-8')
                    self.send_header('Content-Length',str(len(body)))
                    self.send_header('Cache-Control','no-store')
                    self.end_headers()
                    return self.wfile.write(body)
                return self.send_error(404)
        except (KeyError,TypeError,ValueError,OverflowError):return self.respond(400,b'{"error":"invalid options"}')
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
        except Exception:
            traceback.print_exc()
            return self.send_error(500)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--port',type=int,default=8778)
    args=parser.parse_args()
    url=f'http://127.0.0.1:{args.port}/'
    if args.open:
        try:
            with urlopen(url+'v3/status',timeout=1) as r:
                if json.loads(r.read()).get('app')=='ashare-v3':
                    webbrowser.open(url);return
        except (OSError,ValueError):pass
    if not (ROOT/'v3.html').is_file():raise RuntimeError('先构建第三版')
    server.MARKET=DB;server.SAMPLE=False;server.REFERENCE=DATA/'reference'
    server.AVAILABLE=read(server.REFERENCE/'settings.json')['fields']
    assert read(OUT/'comparison.json')['data']==read(OUT/'finance.json')['created']
    signals()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Site) as http:
        print('第三版研究台',url,'按 Ctrl+C 关闭',flush=True)
        if args.open:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
