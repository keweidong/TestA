"""Time leakage, accounting, execution, UI data and persistence regression checks."""
import unittest,tempfile,sqlite3
from datetime import datetime
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from .settings import *
from .market import Market,execute,snapshot
from .analyze import env,measure,section,group
from .walk import masks,periods
from .criteria import verdict
from .prepare import limits
from .paper import Accounts,Conflict
from .diagnostics import bootstrap
from .refresh import cutoff,score
from v2.tape import tape
from v3.signals import ordering

class Research(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t=Market()
        cls.r=read(OUT/'results.json')
    def test_previous_957_days_reproduced(self):
        t=SimpleNamespace(**vars(tape()))
        t.rank,t.top=ordering(0)
        for p,r in [(POLICY,read(DATA/'v3/grid.json')['more']['50']['buffer']),
                    (CONTROL,read(DATA/'v2/presets.json')['results']['50'])]:
            a=execute(t,p)
            self.assertEqual(len(a['path']),958)
            self.assertEqual([x[0] for x in a['path']],[x[0] for x in r['path']])
            np.testing.assert_allclose([x[1:6] for x in a['path']],[x[1:6] for x in r['path']],atol=5.1e-8,rtol=0)
            self.assertAlmostEqual(a['turn']/len(a['rounds']),r['stats']['turnover'],7)
            self.assertAlmostEqual(a['fees'],r['stats']['fees'],2)
    def test_purging(self):
        day=np.arange('2011-01-01','2014-12-31',dtype='datetime64[D]')
        tid=np.arange(len(day))
        bounds=list(periods('2014-01-01'))[0][1]
        tr,ca,te=masks(tid,np.ones(len(day)),day,bounds)
        self.assertEqual(tid[tr][-1]+6,tid[ca][0])
        self.assertEqual(tid[ca][-1]+6,tid[te][0])
        y=np.ones(len(day));y[te]=np.nan
        self.assertTrue(np.array_equal(masks(tid,y,day,bounds)[2],te))
    def test_real_time_folds(self):
        folds=self.r['folds'];t=self.t
        self.assertEqual(len(folds),26)
        self.assertEqual(sum(f['complete'] for f in folds),25)
        self.assertEqual(sum(f['days'] for f in folds),len(t.date)-1)
        self.assertEqual(self.r['plan']['sha'],digest(PLAN))
        self.assertEqual(self.r['criteria']['sha'],digest(self.r['criteria']['rule']))
        self.assertLess(self.r['criteria']['locked'],self.r['walkDate'])
        for f in folds:
            self.assertTrue(f['fitFirst']<f['fitThrough']<f['calFirst']<f['calThrough']<f['first']<=f['last'])
            self.assertEqual(f['first'],t.date[f['a']])
            self.assertGreater(f['slope'],0)
        self.assertEqual([f['b'] for f in folds[:-1]],[f['a'] for f in folds[1:]])
        self.assertEqual([0,len(t.date)-1],[folds[0]['a'],folds[-1]['b']])
        for i in range(len(t.date)):
            row=t.rank[i]
            np.testing.assert_array_equal(np.sort(row[row>0]),np.arange(1,np.count_nonzero(row)+1))
        self.assertTrue(np.array_equal(t.rank>0,np.isfinite(t.prob)))
    def test_last_day_scoring(self):
        import lightgbm as lgb
        t=self.t;folder=HISTORY/'2026';m=MODELS/'2026H2'
        record=read(m/'fold.json')
        tid=load_array(folder,'tid');take=tid==tid[-1]
        sid=load_array(folder,'sid')[take]
        self.assertTrue(np.isnan(load_array(folder,'y')[take]).all())
        p,z=score(load_array(folder,'x')[take],lgb.Booster(model_file=str(m/'model.txt')),record['settings']['cal'])
        np.testing.assert_array_equal(t.prob[-1,sid],p)
        np.testing.assert_array_equal(t.top[-1],sid[np.argsort(-z,kind='stable')][:100])
    def test_windows_rebase_and_trend(self):
        r=self.r;d=pd.DataFrame(r['daily']);t=self.t
        self.assertEqual(env([10,.05,.25]),('震荡','高波动'))
        self.assertEqual(env([10,-.051,.249]),('下行','常态波动'))
        self.assertAlmostEqual(measure([.5,.8,.6,.9])[1],-.25)
        for k,n in [(63,147),(126,144),(242,139)]:
            w=r['windows'][str(k)]
            self.assertEqual(len(w),n)
            for i,item in enumerate(w):
                self.assertEqual(item['a'],i*21)
                self.assertEqual(item['b']-item['a'],k)
                self.assertEqual((item['trend'],item['vol']),env(t.index[item['a']]))
                v=d.iloc[item['a']:item['b']+1]
                for col,rk,dk in [('low','r','dd'),('base','c','cd')]:
                    self.assertAlmostEqual(item[rk],v[col].iloc[-1]/v[col].iloc[0]-1,6)
                    self.assertAlmostEqual(item[dk],(v[col]/v[col].cummax()-1).min(),6)
        half=group('完整半年',r['folds'][:-1])
        self.assertEqual(verdict([half]+r['groups']['63']),r['verdict'])
        self.assertFalse(r['verdict']['passed'])
        self.assertEqual((half['wins'],half['n']),(11,25))
        for key,delta in [('low','r'),('base','c')]:
            self.assertAlmostEqual(np.prod([1+x[delta] for x in r['folds']]),1+r[key]['total'],5)
    def test_price_rules_and_cutoff(self):
        dates=np.array(['2020-08-21','2020-08-24'],'datetime64[D]')
        st=limits(np.array(['创业板','主板','科创板']),dates,np.array([[1100,1050,800],[1100,950,1200]]),np.full((2,3),1000))
        np.testing.assert_array_equal(st,[[1,1,2],[0,2,1]])
        self.assertEqual(cutoff(datetime(2026,12,17,15,59)),'2026-12-16')
        self.assertEqual(cutoff(datetime(2026,12,17,16)),'2026-12-17')
    def test_same_path_bootstrap(self):
        a=np.array([1,2,.5,.8,2,.9,1.1])
        b=bootstrap(np.column_stack((a,a)),3,25)
        self.assertEqual(b['annual'],[0.,0.,0.])
        self.assertEqual(b['dd'],[0.,0.,0.])
    def test_execution_and_costs(self):
        t=self.t;d=pd.DataFrame(self.r['daily'])
        for name,p,field in [('low',POLICY,'lt'),('base',CONTROL,'bt')]:
            a=execute(t,p)
            self.assertAlmostEqual(a['fees'],self.r[name]['cost'],2)
            self.assertAlmostEqual(a['turn'],d[field].sum(),5)
            np.testing.assert_allclose(d[name],np.array([x[1] for x in a['path']]),atol=1e-9,rtol=0)
            lookup={day:i for i,day in enumerate(t.date)}
            for signal,date,s,side,why,status,price,amount,fee,qty,rk in a['orders']:
                self.assertLess(lookup[signal],lookup[date])
                if status=='成交':
                    self.assertNotIn(t.state[lookup[date],s],(3,4,5,1 if side=='买入' else 2))
                    self.assertAlmostEqual(amount*(8 if side=='买入' else 13)/10000,fee,delta=.0051)
                else:self.assertEqual(fee,0.)
        limit=read(OUT/'checks.json')['limited']
        self.assertEqual(limit['maxN'],50)
        self.assertEqual(limit['maxBase'],50)
        self.assertEqual(limit['criteria']['rows'][0]['wins'],12)
        self.assertFalse(limit['criteria']['passed'])
    def test_account_conservation_and_no_future(self):
        t=self.t
        end=len(t.date)-11;beg=end-75
        x=snapshot(t,beg,end,1000000)
        self.assertAlmostEqual(x['cash']+sum(r['value'] for r in x['positions']),x['wealth'],delta=.3)
        part=SimpleNamespace(**vars(t))
        for k in ['date','bench','top',*LIVE_KEYS]:setattr(part,k,getattr(t,k)[:end+1])
        self.assertEqual(snapshot(part,beg,end,1000000),x)
        first=snapshot(t,end,end,1000000)
        self.assertEqual((first['cash'],len(first['positions']),len(first['orders']),len(first['plan'])),(1000000,0,0,50))
    def test_account_persistence_idempotency_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'temp.sqlite'
            db=Accounts(self.t,file);f=db.state('forward')
            with self.assertRaises(Conflict):db.advance('forward',0,1)
            x=db.create('独立回放',self.t.date[-30],800000)
            with self.assertRaises(ValueError):db.create('独立回放',BASE_DATE,800000)
            with self.assertRaises(ValueError):db.create('新回放',BASE_DATE,1)
            def advance(_):
                try:return db.advance(x['id'],0,5)['rev']
                except Conflict:return -1
            with ThreadPoolExecutor(2) as ex:self.assertEqual(sorted(ex.map(advance,range(2))),[-1,1])
            y=Accounts(self.t,file).state(x['id'])
            self.assertEqual(y['data']['asof'],self.t.date[-25])
            self.assertEqual(db.state('forward')['data'],f['data'])
            z=db.advance(x['id'],1,-1)
            self.assertEqual(z['control'][:len(y['control'])],y['control'])
            self.assertEqual([c[0] for c in z['control']],[v[0] for v in z['data']['path']])
            self.assertAlmostEqual(z['control'][-1][1],execute(self.t,CONTROL,len(self.t.date)-30,capital=800000)['path'][-1][1],8)
            self.assertEqual(z['data'],snapshot(self.t,len(self.t.date)-30,len(self.t.date)-1,800000))
            self.assertEqual(z['data']['orders'][:len(y['data']['orders'])],y['data']['orders'])
            with self.assertRaises(Conflict):db.advance(x['id'],2,1)

if __name__=='__main__':unittest.main()
