"""Run the v2 interface locally. The existing experiment page remains accessible under /v1."""
from .common2 import *
from .publish import rankings,history
from .engine import backtest,options,tape,simulate
import argparse,webbrowser,threading,traceback,csv,io
from urllib.parse import urlparse,parse_qs
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
import server as original

LOCK=threading.BoundedSemaphore(2)
def ledger(query):
    t=tape()
    trades=simulate(t,options(query,t),True)
    codes=read(OUT/'models.json')['stocks']
    buf=io.StringIO(newline='')
    w=csv.writer(buf)
    w.writerow(['信号日','执行日','代码','名称（快照）','方向','处理结果','开盘价','金额或核销额','成本','等效股数'])
    for d,e,s,*rest in trades:
        name=codes[s][2]
        if name and name[0] in '=+-@':name="'"+name
        w.writerow([d,e,codes[s][1],name,*rest])
    return buf.getvalue().encode('utf-8-sig')

class API(original.HTTP):
    def do_GET(self):
        if not self.hostok():return self.send_error(403)
        u=urlparse(self.path)
        if u.path in ('/','/v2.html','/index.html'):
            return self.respond(200,(ROOT/'v2.html').read_bytes(),'text/html')
        if u.path=='/v1':
            v1=(ROOT/'index.html').read_text(encoding='utf8').replace('<body>','<body><a href="/" style="display:block;background:#073d39;padding:7px 5%;color:white;text-decoration:none">← 返回第二版研究台</a>',1)
            return self.respond(200,v1.encode('utf8'),'text/html')
        if not u.path.startswith('/v2/'):return super().do_GET()
        if len(u.query)>550:return self.send_error(400)
        try:
            q={k:v[0] for k,v in parse_qs(u.query,strict_parsing=True).items()}
            if u.path=='/v2/status':return self.respond(200,original.json_response(dict(app='ashare-v2',created=tape().created)))
            with LOCK:
                if u.path=='/v2/ranks':o=rankings(q['date'])
                elif u.path=='/v2/history':o=history(int(q['sid']),q['date'])
                elif u.path=='/v2/backtest':o=backtest(q)
                elif u.path=='/v2/trades.csv':
                    body=ledger(q)
                    self.send_response(200)
                    self.send_header('Content-Disposition','attachment; filename="trades.csv"')
                    self.send_header('Content-Type','text/csv; charset=utf-8')
                    self.send_header('Content-Length',str(len(body)))
                    self.send_header('Cache-Control','no-store')
                    self.end_headers()
                    return self.wfile.write(body)
                else:return self.send_error(404)
                return self.respond(200,original.json_response(o))
        except (KeyError,TypeError,ValueError,OverflowError):return self.respond(400,b'{"error":"invalid parameters"}')
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
        except Exception:
            traceback.print_exc()
            return self.send_error(500)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8777)
    parser.add_argument('--open',action='store_true')
    args=parser.parse_args()
    url=f'http://127.0.0.1:{args.port}/'
    if args.open:
        try:
            with urlopen(url+'v2/status',timeout=1) as r:
                if json.loads(r.read()).get('app')=='ashare-v2':
                    webbrowser.open(url)
                    return
        except (OSError,ValueError):pass
    original.SAMPLE=False
    original.MARKET=DB
    original.REFERENCE=DATA/'reference'
    ref=read(original.REFERENCE/'settings.json')
    original.AVAILABLE=ref['fields']
    if (DATA/'last-trial.json').exists():
        trial=read(DATA/'last-trial.json')
        if trial['settings']['folds']==ref['folds']:original.STATE.update(state='done',note='上次试验结果',result=trial)
    if not (ROOT/'v2.html').is_file():raise RuntimeError('先运行 python -m v2.publish')
    if read(OUT/'models.json')['created']!=tape().created:raise RuntimeError('回测输入版本不一致')
    with ThreadingHTTPServer(('127.0.0.1',args.port),API) as http:
        print('第二版研究台',url,'按 Ctrl+C 结束',flush=True)
        if args.open:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
