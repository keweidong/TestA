"""Local-only historical explorer and persistent simulation ledger."""
from .settings import *
from .market import Market,extensions
from .paper import Accounts,Conflict
from v3.serve import Site as Older
import webbrowser,argparse,threading,traceback
from urllib.parse import parse_qs,urlparse
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
from server import json_response
import server

class Service:
    def __init__(self,db=PAPER_DB):
        self.db=db;self.mutex=threading.RLock();self.files=None
        self.accounts()
    def accounts(self):
        with self.mutex:
            files=extensions()
            if files!=self.files:
                self.store=Accounts(Market(forward=True),self.db)
                self.files=files
            return self.store

class Site(Older):
    def do_GET(self):
        if not self.hostok():return self.send_error(403)
        url=urlparse(self.path)
        if url.path in ('/','/index.html','/v4.html'):
            return self.respond(200,(ROOT/'v4.html').read_bytes(),'text/html')
        if not url.path.startswith('/v4/'):return super().do_GET()
        if len(url.query)>100:return self.send_error(400)
        try:
            if url.path=='/v4/status':return self.reply(dict(app='ashare-v4',end=BASE_DATE,latest=self.server.service.accounts().t.date[-1]))
            if url.path=='/v4/paper':
                key=parse_qs(url.query).get('id',['demo'])[0]
                return self.reply(self.server.service.accounts().state(key))
            return self.send_error(404)
        except ValueError as exc:return self.reply(dict(error=str(exc)),400)
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
        except Exception:
            traceback.print_exc();return self.reply(dict(error='读取模拟账户失败'),500)

    def reply(self,obj,status=200):
        self.respond(status,json_response(obj))

    def do_POST(self):
        if (not self.hostok() or self.headers.get('Origin')!='http://'+self.headers.get('Host','') or
            self.headers.get('X-Paper-Request')!='v4' or self.headers.get_content_type()!='application/json'):
            return self.send_error(403)
        if self.path not in ('/v4/create','/v4/advance'):return self.send_error(404)
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 1<=size<=1024:return self.send_error(400)
            options=json.loads(self.rfile.read(size))
            store=self.server.service.accounts()
            if self.path=='/v4/create':return self.reply(store.create(**options))
            return self.reply(store.advance(**options))
        except Conflict as exc:return self.reply(dict(error=str(exc)),409)
        except ValueError as exc:return self.reply(dict(error=str(exc)),400)
        except (KeyError,TypeError,OverflowError):return self.reply(dict(error='参数无效'),400)
        except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass
        except Exception:
            traceback.print_exc();return self.reply(dict(error='账户写入失败，请刷新后核对'),500)
def make(port,file=PAPER_DB):
    server.MARKET=DB;server.SAMPLE=False;server.REFERENCE=DATA/'reference'
    server.AVAILABLE=read(server.REFERENCE/'settings.json')['fields']
    service=Service(file)
    http=ThreadingHTTPServer(('127.0.0.1',port),Site)
    http.service=service
    return http
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8779)
    p.add_argument('--open',action='store_true')
    q=p.parse_args()
    url=f'http://127.0.0.1:{q.port}/'
    if q.open:
        try:
            with urlopen(url+'v4/status',timeout=1) as r:
                if json.loads(r.read()).get('app')=='ashare-v4':
                    webbrowser.open(url);return
        except (OSError,ValueError):pass
    if not (ROOT/'v4.html').is_file():raise RuntimeError('请先构建第四版')
    with make(q.port) as http:
        print('第四版研究台',url,'按 Ctrl+C 关闭',flush=True)
        if q.open:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
