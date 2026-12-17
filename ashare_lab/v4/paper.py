"""Local accounts. A revision can only move forward with a matching market history."""
from .market import snapshot,execute
from .settings import *
import sqlite3,uuid,re
from contextlib import closing

class Conflict(ValueError):
    pass
def encode(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(',',':'))

def examples(t):
    end=t.date.index(BASE_DATE)
    return [('demo','历史回放 · 示例','history',end-245,end-10),
            ('forward','前瞻观察 · 低换手 50','forward',end,end)]

def companion(t,start,end,capital):
    raw=execute(t,CONTROL,start,end,capital)['path']
    return [[d,num(nav,9),num(dd),num(fees,2),num(turn),n] for d,nav,_,dd,_,n,_,turn,fees,_ in raw]

class Accounts:
    def __init__(self,t,file=PAPER_DB):
        self.t=t;self.file=file
        with closing(self.db()) as db,db:
            db.execute('''CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, name TEXT NOT NULL,
                  mode TEXT NOT NULL, created TEXT NOT NULL, rev INTEGER NOT NULL, payload TEXT NOT NULL)''')
            db.execute('''CREATE TABLE IF NOT EXISTS audit(id TEXT, rev INTEGER, stamp TEXT,
                  asof TEXT, digest TEXT, PRIMARY KEY(id,rev))''')
            db.execute('''CREATE TABLE IF NOT EXISTS control(id TEXT PRIMARY KEY, rev INTEGER NOT NULL,
                  payload TEXT NOT NULL, digest TEXT NOT NULL)''')
            db.execute('BEGIN IMMEDIATE')
            for row in db.execute('SELECT * FROM accounts WHERE id NOT IN (SELECT id FROM control)').fetchall():
                x=json.loads(row['payload'])
                base=companion(t,t.date.index(x['start']),t.date.index(x['asof']),x['capital'])
                db.execute('INSERT INTO control VALUES(?,?,?,?)',(row['id'],row['rev'],encode(base),digest(base)))
            for key,title,mode,start,end in examples(t):
                if db.execute('SELECT 1 FROM accounts WHERE id=?',(key,)).fetchone():continue
                self.insert(db,key,title,mode,start,end,POLICY['capital'])
    def db(self):
        db=sqlite3.connect(self.file,timeout=20)
        db.row_factory=sqlite3.Row
        return db
    def audit(self,db,key,rev,x):
        db.execute('INSERT INTO audit VALUES(?,?,?,?,?)',(key,rev,now(),x['asof'],digest(x)))
    def insert(self,db,key,title,mode,start,end,capital):
        data=snapshot(self.t,start,end,capital)
        db.execute('INSERT OR IGNORE INTO accounts VALUES(?,?,?,?,0,?)',(key,title,mode,now(),encode(data)))
        if db.execute('select changes()').fetchone()[0]:
            self.audit(db,key,0,data)
            base=companion(self.t,start,end,capital)
            db.execute('INSERT INTO control VALUES(?,?,?,?)',(key,0,encode(base),digest(base)))
    def state(self,key='demo'):
        with closing(self.db()) as db,db:
            db.execute('BEGIN')
            row=db.execute('SELECT * FROM accounts WHERE id=?',(key,)).fetchone()
            if row is None:raise ValueError('账户不存在')
            base=db.execute('SELECT * FROM control WHERE id=? AND rev=?',(key,row['rev'])).fetchone()
            if not base:raise Conflict('对照账本版本不匹配')
            comp=json.loads(base['payload'])
            if digest(comp)!=base['digest']:raise Conflict('对照账本校验未通过')
            menu=[dict(x) for x in db.execute('SELECT id,name,mode,rev FROM accounts ORDER BY rowid')]
        a=json.loads(row['payload'])
        return dict(menu=menu,id=key,name=row['name'],rev=row['rev'],mode=row['mode'],data=a,control=comp,
                    created=row['created'],last=self.t.date[-1],remaining=len(self.t.date)-1-self.t.date.index(a['asof']),
                    extra=self.t.date[self.t.date.index(BASE_DATE)+1:])
    def create(self,name,start,capital):
        if not isinstance(name,str) or not re.fullmatch(r"[\w \-·（）()]{1,30}",name) or not name.strip():
            raise ValueError('名称可用 1 至 30 个汉字、字母、数字、空格或短横线')
        if type(capital)!=int or not 100000<=capital<=100000000:raise ValueError('初始资金须为 10 万至 1 亿元的整数')
        if start not in self.t.date:raise ValueError('请选择已有行情的交易日')
        day=self.t.date.index(start)
        key=uuid.uuid4().hex
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT id FROM accounts WHERE name=?',(name.strip(),)).fetchone():raise ValueError('已存在同名账户')
            self.insert(db,key,name.strip(),'forward' if start==self.t.date[-1] else 'history',day,day,capital)
        return self.state(key)
    def advance(self,id,rev,step):
        if type(step)!=int or step not in (1,5,-1) or type(rev)!=int:raise ValueError('推进参数无效')
        with closing(self.db()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM accounts WHERE id=?',(id,)).fetchone()
            if not row:raise ValueError('账户不存在')
            if row['rev']!=rev:raise Conflict('其他页面已更新此账户，请重新读取')
            t=self.t;x=json.loads(row['payload'])
            a=t.date.index(x['start']);b=t.date.index(x['asof'])
            to=min(b+step,len(t.date)-1) if step>0 else len(t.date)-1
            if b>=to:raise Conflict('已到行情末日，等待下一交易日收盘')
            # Replaying to the saved close must reproduce positions, pending orders,
            # quotes, path and preview before any newly observed day may be posted.
            old=db.execute('SELECT digest FROM audit WHERE id=? AND rev=?',(id,rev)).fetchone()
            if not old or digest(x)!=old[0] or digest(snapshot(t,a,b,x['capital']))!=old[0]:
                raise Conflict('行情、规则或原账本发生变化，保留旧账，请另建账户')
            y=snapshot(t,a,to,x['capital'])
            if y['path'][:len(x['path'])]!=x['path'] or y['orders'][:len(x['orders'])]!=x['orders']:
                raise Conflict('历史账本变动，已阻止追溯修改')
            base=companion(t,a,to,x['capital'])
            prior=db.execute('SELECT digest FROM control WHERE id=? AND rev=?',(id,rev)).fetchone()
            if not prior or digest(base[:len(x['path'])])!=prior[0]:
                raise Conflict('普通组历史变动，已阻止追溯修改')
            db.execute('UPDATE control SET rev=?,payload=?,digest=? WHERE id=?',(rev+1,encode(base),digest(base),id))
            db.execute('UPDATE accounts SET rev=?,payload=? WHERE id=?',(rev+1,encode(y),id))
            self.audit(db,id,rev+1,y)
        return self.state(id)
