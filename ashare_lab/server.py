"""Local, read-only market queries and isolated experiment runs. Bind loopback only."""
from common import *
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
import threading,uuid,subprocess,webbrowser,argparse,re,traceback
LOCK=threading.Lock()
STATE=dict(state='idle',note='')
def json_response(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')
def detail(symbol):
    if not re.fullmatch(r'\d{6}\.(SH|SZ|BJ)',symbol):raise ValueError()
    with connect(MARKET,True) as m:
        r=m.execute("select sid from securities where symbol=?",[symbol]).fetchone()
        if not r:raise ValueError()
        s=r[0]
        dates=m.sql('select cast(trade_date as varchar) from calendar order by tid').fetchall()
        with connect(REFERENCE/'results.duckdb',True) as out:
            rows=out.execute('select tid,pool,extended,tree from predictions where sid=? order by tid desc limit 12',[s]).fetchall()
        if not rows:return dict(recent=[],features=None)
        vals=dict(m.execute('select tid,return5 from outcomes where sid=? and tid>=?',[s,rows[-1][0]]).fetchall())
        recent=[[dates[t][0],p,e,l,vals.get(t)] for t,p,e,l in rows]
        cur=m.execute('select * exclude(sid,tid) from factors where sid=? and tid=?',[s,rows[0][0]])
        return dict(recent=recent,features=dict(zip([c[0] for c in cur.description],cur.fetchone())))
def experiment(fields,trial):
    folder=DATA/'trials'/trial
    try:
        from train import run
        from evaluate import evaluate
        run(MARKET,folder,fields)
        data=evaluate(MARKET,folder,SAMPLE)
        result=dict(id=trial,overview={'ALL_0':data['overview']['ALL_0']},settings=data['settings'])
        dump(DATA/('sample-trial.json' if SAMPLE else 'last-trial.json'),result)
        with LOCK:STATE.update(state='done',note='重训完成，原模型与配对基准已保留。',result=result)
    except Exception:
        traceback.print_exc()
        with LOCK:STATE.update(state='error',note='试验未完成，请查看本地控制台。')
class HTTP(BaseHTTPRequestHandler):
    def hostok(self):
        return self.headers.get('Host') in [f'{host}:{self.server.server_port}' for host in ('127.0.0.1','localhost')]
    def respond(self,code,body,ctype='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',ctype+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if not self.hostok():return self.send_error(403)
        u=urlparse(self.path)
        try:
            if u.path in ('/','/index.html'):
                return self.respond(200,(ROOT/'index.html').read_bytes(),'text/html')
            if u.path=='/favicon.ico':return self.respond(204,b'')
            if u.path=='/api/stock':
                return self.respond(200,json_response(detail(parse_qs(u.query).get('symbol',[''])[0])))
            if u.path=='/api/status':
                with LOCK:b=json_response(dict(application='ashare_lab',**STATE))
                return self.respond(200,b)
        except ValueError:return self.send_error(400)
        except Exception:
            traceback.print_exc()
            return self.send_error(500)
        return self.send_error(404)
    def do_POST(self):
        h=self.headers
        if (not self.hostok() or h.get('Origin')!='http://'+h.get('Host','') or
            h.get('X-Lab-Request')!='train' or h.get_content_type()!='application/json'):return self.send_error(403)
        if self.path!='/api/train':return self.send_error(404)
        try:
            n=int(h.get('Content-Length','0'))
            if n<=0 or n>5000:raise ValueError()
            keys=json.loads(self.rfile.read(n))['fields']
            if not isinstance(keys,list) or not keys or any(not isinstance(x,str) for x in keys):raise ValueError()
            if not set(keys)<=set(AVAILABLE) or len(set(keys))!=len(keys):raise ValueError()
        except (KeyError,TypeError,ValueError):return self.send_error(400)
        with LOCK:
            if STATE['state']=='running':return self.send_error(409)
            trial=uuid.uuid4().hex[:12]
            STATE.clear()
            STATE.update(state='running',note=f'正在重训 {len(keys)} 个因子。可切换页面，训练结束前请保留本地服务。')
            threading.Thread(target=experiment,args=(keys,trial),daemon=False).start()
        self.respond(202,b'{}')
def main():
    global MARKET,REFERENCE,AVAILABLE,SAMPLE
    p=argparse.ArgumentParser()
    p.add_argument('--sample',action='store_true')
    p.add_argument('--open',action='store_true')
    p.add_argument('--port',type=int,default=8776)
    args=p.parse_args()
    SAMPLE=args.sample
    MARKET=DATA/'sample.duckdb' if SAMPLE else DB
    REFERENCE=DATA/('sample' if SAMPLE else 'reference')
    AVAILABLE=json.loads((REFERENCE/'settings.json').read_text(encoding='utf8'))['fields']
    last=DATA/('sample-trial.json' if SAMPLE else 'last-trial.json')
    if last.exists():
        saved=json.loads(last.read_text(encoding='utf8'))
        if saved['settings']['folds']==json.loads((REFERENCE/'settings.json').read_text(encoding='utf8'))['folds']:
            STATE.update(state='done',note='上次试验结果',result=saved)
    url=f'http://127.0.0.1:{args.port}/'
    if args.open:
        from urllib.request import urlopen
        try:
            with urlopen(url+'api/status',timeout=1) as running:
                if json.loads(running.read()).get('application')=='ashare_lab':
                    webbrowser.open(url)
                    return
        except (OSError,ValueError):pass
    with ThreadingHTTPServer(('127.0.0.1',args.port),HTTP) as server:
        print('本地研究台',url,'按 Ctrl+C 停止。',flush=True)
        if args.open:webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
