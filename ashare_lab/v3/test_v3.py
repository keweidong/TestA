"""Regression, timing, cost and accounting checks for the third edition."""
from .engine import *
from .finance import DB3,map_rows,score_day
from .signals import blend
from .compare import specs
from .settings import DB,PRESETS
from types import SimpleNamespace
from v2.test_v2 import sample
import unittest

def fixture(length=10):
    t=sample(length)
    t.date=[str(i).zfill(3) for i in range(length)]
    arr=SimpleNamespace(index=np.tile([3800.,3800.,.15],(length,1)),
          vol=np.full_like(t.op,.02),quality=np.full_like(t.op,.5),cov=np.ones_like(t.op,bool))
    rank=np.tile([1,2],(length,1))
    return t,arr,rank,np.argsort(rank,axis=1)

def scenario(bundle,ledger=False,**kw):
    q=params({**PLAIN,**dict(step=1,size=10,fee=0,slip=0,sell=0),**kw},bundle[0])
    return simulate(*bundle,q,ledger)

class ExecutionTests(unittest.TestCase):
    def test_gap_stop_at_following_open_and_lockout(self):
        f=fixture()
        t=f[0];t.close[2,0]=9
        t.op[3,0]=7
        r=scenario(f,hard=8,cool=3)
        self.assertEqual(r['stats']['stops'],1)
        self.assertEqual(r['stops'][0][:4],['002','003',0,'成本止损'])
        self.assertAlmostEqual(r['stops'][0][7],-.30)
        log=scenario(f,True,hard=8,cool=3)
        bought=[z[1] for z in log if z[2]==0 and z[3]=='买入' and z[5]=='成交']
        self.assertEqual(bought[:2],['001','007'])
    def test_locked_sell_persists_through_rebalance(self):
        f=fixture()
        t=f[0];t.close[1,0]=9
        t.state[2,0]=2
        t.state[3,0]=3;t.op[3,0]=np.nan
        t.op[4,0]=8.8
        out=scenario(f,hard=8,cool=2)
        a=out['stops'][0]
        self.assertEqual((a[0],a[1],a[6]),('001','004',2))
        self.assertAlmostEqual(a[7],-.12)
    def test_trail_relative_to_high_close(self):
        f=fixture()
        f[0].close[1,0]=13
        f[0].close[2,0]=11.4
        out=scenario(f,hard=8,trail=12,step=5)
        self.assertEqual(out['stops'][0][:4],['002','003',0,'移动止损'])
        self.assertEqual(out['stats']['exits'],1)
    def test_future_prices_do_not_change_prior_values(self):
        f=fixture()
        r=scenario(f,trail=12,risk=1)
        f[0].close[6:,0]=5
        f[0].op[7:,0]=4.5
        f[1].index[6:,1]=6000
        b=scenario(f,trail=12,risk=1)
        self.assertEqual(r['path'][:6],b['path'][:6])
    def test_budget_and_cap(self):
        p=params({},tape())
        self.assertAlmostEqual(risk_budget([4,3,.1],p),1)
        self.assertAlmostEqual(risk_budget([3,4,.4],p),.3)
        w=weights(list(range(20)),.7,np.r_[.001,np.ones(19)*.1],p)
        self.assertAlmostEqual(sum(w.values()),.7)
        self.assertLessEqual(max(w.values()),.7*1.5/20+1e-8)
    def test_retention_and_replacement(self):
        cfg=params({},tape())
        row=np.arange(1,601)
        held=list(range(200,220))
        retained,_=pick(held,row,np.arange(500),set(),cfg)
        self.assertEqual(len(set(held)&set(retained)),15)
        keep,_=pick(range(55,75),row,np.arange(500),set(),cfg)
        self.assertEqual(keep,list(range(55,75)))
        row[55]=0
        keep,_=pick(range(55,75),row,np.arange(500),{57},cfg)
        self.assertNotIn(55,keep);self.assertNotIn(57,keep)
    def test_input_boundaries(self):
        for q in [dict(finance=-1),dict(rotate=0),dict(hard='nan'),dict(target_vol=0),dict(fee='inf'),dict(risk=2),dict(band=110),dict(foo=True),dict(start=tape().date[-1])]:
            with self.assertRaises(ValueError):params(q,tape())

class FinancialTests(unittest.TestCase):
    def test_late_correction_cannot_displace_newer_report(self):
        df=pd.DataFrame(dict(period=pd.to_datetime(['2021-12-31','2022-03-31','2022-06-30']),
               effective=pd.to_datetime(['2022-08-03','2022-08-02','2022-08-05']),sid=[0]*3,rid=[0,1,2]))
        days=np.array(['2022-08-01','2022-08-02','2022-08-03','2022-08-04','2022-08-05','2025-01-01'],'datetime64[D]')
        np.testing.assert_array_equal(map_rows(df,days,1)[:,0],[-1,1,1,1,2,-1])
    def test_missing_and_full_panel(self):
        raw=np.array([[np.nan,2,3,4],[1,2,np.nan,np.nan],[4,4,4,4]])
        scores,live=score_day(raw)
        self.assertEqual(scores[1],.5);self.assertEqual(live.tolist(),[True,False,True])
        a=signals();pos,_=ordering(20)
        self.assertTrue((pos[~a.cov]==a.pos[~a.cov]).all())
        self.assertTrue(np.array_equal(np.sort(pos,axis=1),np.sort(a.pos,axis=1)))
        self.assertTrue(np.array_equal(blend(a.pos,a.quality,a.cov,0),a.pos))
        self.assertTrue(np.isfinite(a.quality).all())
    def test_all_financial_dates_and_counts(self):
        with connect(DB3,True) as db:
            n,m,bad=db.sql("""select count(*),sum(usable::int),count(*) filter(where
                rid is not null and (effective>trade_date or notice>=trade_date or entered>=trade_date
                 or revised>=trade_date or datediff('day',period,trade_date)>550)) from factors""").fetchone()
            stats=read(OUT/'finance.json')
            self.assertEqual((n,m,bad),(stats['n'],stats['live'],0))
            r=db.sql('select cutoff,effective from reports').df()
        with connect(DB,True) as db:days=db.sql('select trade_date from calendar order by tid').df().trade_date.to_numpy()
        np.testing.assert_array_equal(days[np.searchsorted(days,r.cutoff.to_numpy(),side='right')],r.effective.to_numpy())

class Reproduction(unittest.TestCase):
    def test_baseline_every_day_all_sizes(self):
        replay=read(OUT/'presets.json')
        for k in PRESETS:
            checks=run(dict(PLAIN,size=k))
            old=replay[str(k)]['base']
            self.assertEqual([x[:6] for x in checks['path']],old['path'])
            for key in old['stats']:self.assertEqual(checks['stats'][key],old['stats'][key])
    def test_ledger_cash_and_drawdown(self):
        t=tape()
        p=params({},t)
        r=run({})
        log=simulate(t,signals(),*ordering(p['finance']),p,True)
        self.assertFalse(r['counts'].get('退市核销',0))
        cash=CAPITAL;fees=0
        for row in log:
            if row[5]!='成交':continue
            self.assertLess(row[0],row[1])
            cash+=(-1 if row[3]=='买入' else 1)*row[7]-row[8]
            self.assertGreater(cash,-2.)
            fees+=row[8]
        self.assertAlmostEqual(fees,r['stats']['fees'],delta=1.0)
        self.assertAlmostEqual(cash,r['path'][-1][1]*CAPITAL*(1-r['path'][-1][4]),delta=2.)
        nav=np.array([z[1] for z in r['path']])
        self.assertAlmostEqual(min(nav/np.maximum.accumulate(nav)-1),r['stats']['dd'],6)
        self.assertAlmostEqual(sum(v[7] for v in r['path'])/r['stats']['rounds'],r['stats']['turnover'],6)
    def test_sensitivity_scenarios(self):
        g=pd.read_csv(OUT/'module_grid.csv')
        self.assertEqual(len(g),len(PRESETS)*len(specs()))
        rows=pd.read_csv(OUT/'start_dates.csv')
        self.assertEqual(len(rows),50)
        for r in rows[rows.phase.eq(0)].itertuples():
            cell=g[(g['size']==r.size)&(g['case']==r.case)].iloc[0]
            self.assertAlmostEqual(cell.total,r.total,6)
            self.assertAlmostEqual(cell.dd,r.dd,6)
if __name__=='__main__':unittest.main()
