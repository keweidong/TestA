import unittest,contextlib,io
from common import *
import factors,train,ingest
from evaluate import blocks,readjson
class LabTests(unittest.TestCase):
    def input(self):
        rng=np.random.default_rng(146)
        x=(100*np.exp(rng.normal(0,.01,(7,130)).cumsum(axis=1))).astype('float32')
        a=dict(close_px=x,open_px=x*1.01,adj_close=x.copy(),high_px=x*1.03,low_px=x*.98,
            amount_wan=x*50,volume_lots=x*2,turnover_pct=x/20,uncertain=np.zeros_like(x,dtype=bool),
            event_yield=np.zeros_like(x))
        u=pd.DataFrame(dict(exchange=['SH']*3+['BJ']*4,market=['A']*7))
        c=pd.DataFrame(dict(index_close=x.mean(axis=0)))
        return a,u,c
    def calc(self,u,c,a):
        with contextlib.redirect_stdout(io.StringIO()):return factors.compute(u,c,a)
    def test_future_changes(self):
        a,u,c=self.input()
        x,y,m=self.calc(u,c,a)
        a['adj_close'][:,86:]*=1.9
        a['close_px'][:,86:]*=1.9
        a['volume_lots'][:,86:]/=10
        c.iloc[86:,0]=540
        x2,y2,_=self.calc(u,c,a)
        for k in x:np.testing.assert_allclose(x[k][:,:86],x2[k][:,:86],equal_nan=True,err_msg=k)
        self.assertNotEqual(float(y['up5'][:,:86].sum()),float(y2['up5'][:,:86].sum()))
        self.assertEqual(len(m),25)
    def test_label_boundary(self):
        a,u,c=self.input()
        a['uncertain'][0,80]=True
        a['adj_close'][1,80]=np.nan
        a['adj_close'][2,80]=a['adj_close'][2,75]
        x,y,_=self.calc(u,c,a)
        self.assertTrue(np.isnan(y['up5'][:,-5:]).all())
        self.assertTrue(np.isnan(y['up5'][0,75:80]).all())
        self.assertTrue(np.isnan(y['up5'][1,75]))
        self.assertEqual(y['up5'][2,75],0)
        self.assertTrue(np.isnan(x['r20'][0,80:100]).all())
        self.assertTrue(np.isfinite(x['r20'][0,100]))
    def test_events(self):
        self.assertEqual(ingest.corporate({'FHcontent':'10转4股, 10派5元'}),(.5,.4,True))
        self.assertFalse(ingest.corporate({'FHcontent':''})[2])
        self.assertFalse(ingest.corporate({'FHcontent':'10配3股'})[2])
    def test_uncertainty(self):
        x=np.ones((74,16));x[:,0]=12
        c=blocks(x)
        self.assertEqual(c[1],[[0.,0.],[0.,0.]])
    def test_annual_boundaries(self):
        settings=readjson(DATA/'reference/settings.json')
        for f in settings['folds']:
            self.assertLess(f['train_end'],f['cal_start'])
            self.assertLess(f['cal_end'],f['test_start'])
    def test_pairing_and_independent_metrics(self):
        p=DATA/'reference'
        d=readjson(p/'report.json')
        self.assertEqual(sum(r[6] for r in d['stocks']),d['overview']['ALL_0']['n'])
        with connect(p/'results.duckdb',True) as db:
            n,k=db.execute('select count(*),count(distinct sid*4096+tid) from predictions').fetchone()
            self.assertEqual(n,k)
            for i,m in enumerate(train.MODELS):
                value=db.execute(f"""select avg((({m}>0.5)=(up5>0))::int),avg(pow({m}::double-up5,2))
                      from predictions where up5 is not null and single is not null""").fetchone()
                stats=d['overview']['ALL_0']['models'][i]
                self.assertAlmostEqual(stats['acc'],value[0],7)
                self.assertAlmostEqual(stats['bs'],value[1],7)
                self.assertEqual(sum(r[1] for r in stats['bins']),d['overview']['ALL_0']['n'])
if __name__=='__main__':unittest.main()
