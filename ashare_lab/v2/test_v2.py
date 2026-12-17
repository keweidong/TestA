"""Synthetic execution edge cases and independent checks against the complete local database."""
import unittest
from types import SimpleNamespace
from .engine import options,simulate,backtest
from .models import rank_panel
from .publish import rankings
from .tape import tape
from .common2 import *

def sample(n=6):
    f=np.full((n,2),10.)
    # Test fixture deliberately has fewer names than available slots.
    return SimpleNamespace(date=[str(i) for i in range(n)],state=np.zeros((n,2),'int8'),op=f.copy(),close=f.copy(),
        mult=np.ones_like(f),market=np.full(n,.6),bench=np.ones(n),lot=np.array([100,100]),beat=np.zeros((n,1),'int32'))

class Portfolio(unittest.TestCase):
    def run_case(self,t,ledger=False,**args):
        return simulate(t,options(dict(dict(size=10,step=1,fee=0,slip=0,sell=0),**args),t),ledger)
    def test_next_open_only(self):
        t=sample()
        t.beat[1:,0]=1
        t.op[1,0]=20
        t.close[1:,0]=22
        t.op[2:,0]=22
        x=self.run_case(t)
        self.assertAlmostEqual(x['path'][1][1],1.01)
        self.assertAlmostEqual(x['path'][-1][1],1.01)
        orders=self.run_case(t,True)
        self.assertEqual(orders[0][:4],['0','1',0,'买入'])
        self.assertEqual(orders[1][:4],['1','2',0,'卖出'])
        self.assertEqual(orders[2][:4],['1','2',1,'买入'])
    def test_limits_missing_pending(self):
        t=sample()
        t.state[1,0]=1
        t.beat[2:,0]=1
        t.state[3,0]=3
        t.op[3,0]=np.nan
        t.state[4,0]=2
        t.op[5,0]=t.close[5,0]=9
        x=self.run_case(t)
        self.assertEqual(x['counts']['开盘涨停'],1)
        self.assertEqual(x['counts']['开盘跌停'],1)
        self.assertEqual(x['counts']['无行情'],1)
        self.assertAlmostEqual(x['stats']['total'],-.01)
        self.assertEqual(x['positions'][0][0],1)
    def test_sell_blocked_outside_rebalance(self):
        t=sample(9)
        t.beat[5:,0]=1
        t.state[6,0]=2
        x=self.run_case(t,True,step=5)
        self.assertIn(['5','7',0,'卖出','成交'],[a[:5] for a in x])
    def test_gating_costs_delisting(self):
        t=sample()
        t.market[1:]=.4
        x=self.run_case(t,gate=1,fee=3,slip=5,sell=5)
        self.assertEqual(x['stats']['fees'],210)
        self.assertAlmostEqual(x['stats']['total'],-.00021)
        self.assertFalse(x['positions'])
        t.state[3:,0]=5
        t.op[3:,0]=np.nan
        self.assertAlmostEqual(self.run_case(t,step=5)['stats']['total'],-.10)
    def test_split_and_no_lookahead(self):
        t=sample()
        t.mult[2:,0]=2;t.op[2:,0]=5
        a=self.run_case(t)
        self.assertAlmostEqual(a['stats']['total'],0.)
        t.close[4:,0]*=.5;t.beat[4:,0]=1;t.op[4:,0]=2.5
        b=self.run_case(t)
        self.assertEqual(a['path'][:4],b['path'][:4])
    def test_parameter_validation(self):
        for q in [dict(fee='nan'),dict(size=0),dict(gate=2),dict(order='sr'),dict(start='3',end='2'),dict(slip=-1)]:
            with self.assertRaises(ValueError):options(q,sample())

class Diagnostics(unittest.TestCase):
    def test_tie_quintile_and_ranks(self):
        values=np.arange(15)
        self.assertTrue(np.allclose(by_quintile(np.ones(15),values),7))
        self.assertTrue(np.allclose(by_quintile(values,values),[13,10,7,4,1]))
        a=np.arange(30,dtype='float32')[:,None];b=a.copy();b[15:]*=-1
        t=np.repeat([1,2],15)
        ret=np.arange(30,dtype='float32')
        y=rank_panel(a,t,ret)
        ret[2]=np.nan
        rank_panel(b,t,ret)
        self.assertEqual(y[:15].sum(),7)
        np.testing.assert_array_equal(a[:15],b[:15])
    def test_signal_boundary_and_trained_folds(self):
        m=read(OUT/'models.json')
        self.assertTrue(set(m['marketFields']).isdisjoint(m['stockFields']))
        for f in m['folds']:
            self.assertLess(f['trainEnd'],f['calStart'])
            self.assertLess(f['calEnd'],f['first'])
            self.assertLess(f['marketEnd'],f['first'])
            self.assertEqual(f['beat']['n'],f['up']['n'])
        with connect(FORECASTS,True) as c:
            for p,key,y in [('pbeat','beat','beat'),('pup','up','(return5>0)::integer')]:
                n,bs,acc=c.sql(f"""select count(*),avg(power({p}::double-{y},2)),avg((({p}>.5)={y})::int)
                               from rankings where return5 is not null""").fetchone()
                self.assertEqual(n,m['overall'][key]['n'])
                self.assertAlmostEqual(bs,m['overall'][key]['brier'],6)
                self.assertAlmostEqual(acc,m['overall'][key]['acc'],6)
            mismatches=c.sql("""select count(*) from (
              select beat,return5,median(return5) over(partition by tid) mid from rankings where return5 is not null
            ) where beat!=(return5>mid)::int""").fetchone()[0]
            self.assertEqual(mismatches,0)
            violations=c.sql("""select count(*) from (
              select tid,pos,row_number() over w k,pbeat,lag(pbeat) over w prev from rankings
              window w as(partition by tid order by pos)
            ) where k<>pos or pbeat>prev""").fetchone()[0]
            self.assertEqual(violations,0)
            self.assertEqual(c.sql("select count(return5) from rankings where tid>(select max(tid)-5 from rankings)").fetchone()[0],0)
    def test_factors(self):
        m=read(OUT/'models.json')
        r=read(OUT/'effect.json')
        a=read(OUT/'ablation.json')
        self.assertEqual(len(a['results']['all']),25)
        for y in m['folds']:
            self.assertEqual(len(a['results'][str(y['year'])]),25)
        h=r['periods']['all']
        for part in ['stock','market']:
            mat=np.array(h[part])
            self.assertTrue(np.allclose(mat,mat.T))
            self.assertTrue(np.allclose(np.diag(mat),1))
        with connect(FORECASTS,True) as db:
            cs=db.sql('select tid,corr(r5,return5) as ic from rankings where return5 is not null group by 1').df()
            s=db.sql('select market5,fwd from market where fwd is not null').df()
        self.assertAlmostEqual(h['metrics']['r5']['ic'],cs.ic.mean(),6)
        self.assertAlmostEqual(h['metrics']['market5']['rank'],s.corr('spearman').iloc[0,1],6)
    def test_tape_alignment_and_replay(self):
        t=tape();a=read(OUT/'presets.json')
        for idx in [0,500,-1]:
            r=rankings(t.date[idx])
            self.assertEqual(list(t.beat[idx,:100]),[s[0] for s in r[:100]])
        for size in [10,20,50,100]:
            x=a['results'][str(size)]
            self.assertEqual(x['stats'],backtest(dict(size=size))['stats'])
            p=np.asarray([q[1] for q in x['path']])
            self.assertAlmostEqual(min(p/np.maximum.accumulate(p)-1),x['stats']['dd'],6)
            self.assertTrue(all(0<=q[4]<=1.000001 for q in x['path']))
            self.assertAlmostEqual(np.prod([1+q[1] for q in x['years']])-1,x['stats']['total'],6)
            self.assertAlmostEqual(x['stats']['bench'],t.bench[-1]/t.bench[0]-1,6)
if __name__=='__main__':unittest.main()
