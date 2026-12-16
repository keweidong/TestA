"""Run from this directory. No changes to saved daily or historical predictions."""
import unittest
import json,csv,math,hashlib
from datetime import datetime,timedelta,date
from pathlib import Path
from copy import deepcopy
from model import WEIGHTS,FACTORS,HORIZONS,forecast,settle,direction,novelty
from live import HERE,ROOT,INDEX,CST,record,render,encode,get_json

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))

class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=get_json(HERE/'results'/'history.json')
        cls.data=ROOT/'backtest'/'data'
        cls.settled=[e for e in cls.h['events'] if e['calls']['5'].get('end')]
        cls.days=[r['day'] for r in read(cls.data/'crosscheck'/(INDEX+'.csv'))]
        cls.etfs={c:{r['day']:float(r['close']) for r in read(cls.data/'crosscheck'/(c+'.csv'))}
                   for c in {e['code'] for e in cls.settled}}
        cls.policy={r['id']:r for r in read(cls.data/'policies.csv')}

    def test_unchanged(self):
        self.assertEqual(self.h['sha'],hashlib.sha256((HERE/'model.py').read_bytes()).hexdigest())
        self.assertEqual(len(self.settled),48)
        initial=read(ROOT/'backtest'/'results'/'calls.csv')
        self.assertEqual([(e['day'],e['code'],e['v1'],str(e['calls']['5']['v1hit'])) for e in self.settled],
                         [(r['day'],r['code'],int(r['direction']),r['hit']) for r in initial])
        for name in ['engine.py','sources.py','forecast.py']:
            self.assertEqual((ROOT/name).read_bytes(),(ROOT/'backtest'/'v1'/name).read_bytes())

    def test_240_labels(self):
        self.assertEqual(len(read(HERE/'results'/'price_check.csv')),240)
        self.assertEqual([sum(w) for w in WEIGHTS.values()],[100]*5)
        for e in self.settled:
            prices=self.etfs[e['code']]
            i=self.days.index(e['day'])
            self.assertEqual(e['base'],prices[e['day']])
            for name,a in e['calls'].items():
                h=int(name)
                t=self.days[i+h]
                self.assertEqual(a['end'],t)
                self.assertEqual(a['last'],prices[t])
                delta=prices[t]-prices[e['day']]
                score=sum(x*w for x,w in zip(e['values'],WEIGHTS[h]))
                self.assertAlmostEqual(a['score'],score,4)
                self.assertEqual(a['side'],1 if score>0 else -1)
                self.assertEqual(a['hit'],delta*a['side']>0)
                self.assertEqual(a['v1hit'],delta*e['v1']>0)

    def test_causality(self):
        ix={r['day']:float(r['close']) for r in read(self.data/(INDEX+'.csv'))}
        for e in self.h['events']:
            self.assertLessEqual(e['release'],e['day'])
            self.assertLess(e['inputs']['pre_end'],e['release'])
            self.assertEqual(self.days[self.days.index(e['inputs']['pre_end'])-5],e['inputs']['pre_start'])
            for p in e['refs']:
                self.assertLessEqual(p['date'],e['day'])
                if p['date']==e['day']:self.assertLessEqual(self.policy[p['id']]['stamp'][11:19],'18:30:00')
            for k in e['prior']:
                diff=(date.fromisoformat(e['release'])-date.fromisoformat(self.policy[k]['date'])).days
                self.assertTrue(1<=diff<=60)
            i=self.days.index(e['day'])
            self.assertTrue(all(abs(v)<=1 and math.isfinite(v) for v in e['values']))
            p=self.etfs[e['code']]
            ret=lambda row,d:100*(row[e['day']]/row[self.days[i-d]]-1)
            self.assertAlmostEqual(ret(ix,5),e['inputs']['csi5'])
            self.assertAlmostEqual(ret(ix,20),e['inputs']['csi20'])
            self.assertAlmostEqual(ret(p,3)-ret(ix,3),e['inputs']['rel3'])
            vol={r['day']:float(r['volume']) for r in read(self.data/(e['code']+'.csv'))}
            last=[vol[t] for t in self.days[i-17:i+1]]
            valid=[v for v in last[:-3] if v>0]
            self.assertAlmostEqual(sum(last[-3:])/3/(sum(valid)/len(valid)),e['inputs']['volume_ratio'])

    def test_future_mutation_and_missing(self):
        e=self.settled[0]
        p=self.etfs[e['code']].copy()
        b={r['day']:float(r['close']) for r in read(self.data/(INDEX+'.csv'))}
        v={r['day']:float(r['volume']) for r in read(self.data/(e['code']+'.csv'))}
        archive={x['id']:{'body':e['local']} for x in e['refs']}
        def generate():
            return forecast(e['day'],e['sector'],e['code'],e['v1'],e['refs'],[],archive,'2021-12-18',p,b,v)
        before=generate()
        for t in self.days:
            if t>e['day']:p[t],b[t],v[t]=120.,23.,41.
        self.assertEqual(before,generate())
        v[e['day']]=0
        with self.assertRaises(ValueError):generate()

    def test_splits_and_paired_intervals(self):
        rows=self.h['summary']
        allrows=[r for r in rows if r['mode']=='all']
        self.assertEqual([r['v1hits'] for r in allrows],[21,18,19,21,23])
        self.assertEqual([r['v2hits'] for r in allrows],[32,26,25,23,23])
        self.assertEqual([r['n'] for r in rows if r['mode']=='first'],[22]*5)
        self.assertEqual([r['n'] for r in rows if r['mode']=='separate'],[48,25,22,19,19])
        for s in allrows:
            self.assertLessEqual(s['gap_low'],0)
            self.assertGreaterEqual(s['gap_high'],0)
            self.assertEqual(s['improved']-s['harmed'],s['v2hits']-s['v1hits'])
            self.assertEqual(s['pending'],1)
        for r in [s for s in rows if s['mode']=='open']:
            pairs=[(x['calls'][str(r['h'])],x['open1']) for x in self.settled]
            self.assertEqual(sum((q['last']-start)*q['side']>0 for q,start in pairs),r['v2hits'])

    def test_settlement_and_no_overwrite(self):
        e=deepcopy(self.settled[0])
        for a in e['calls'].values():
            for k in ['end','hit','v1hit','last','actual']:a.pop(k)
        p=self.etfs[e['code']].copy()
        i=self.days.index(e['day'])
        obs=datetime.fromisoformat(e['day']+'T18:30:00+08:00')
        inputs={INDEX:dict(prices={d:1 for d in self.days},error=''),e['code']:dict(prices=p,error='')}
        ledger=[]
        row=dict(event=e,sector=e['sector'])
        record([row],ledger,obs,inputs)
        self.assertEqual(len(ledger),1)
        self.assertFalse(any(q.get('end') for q in ledger[0]['calls'].values()))
        record([dict(event=dict(e,v1=-e['v1']),sector=e['sector'])],ledger,obs,inputs)
        self.assertEqual(ledger[0]['v1'],e['v1'])
        self.assertEqual(len(ledger),1)
        p[self.days[i+1]]=e['base']
        settle(ledger[0],self.days[:i+2],p)
        self.assertFalse(ledger[0]['calls']['1']['hit'])
        self.assertNotIn('hit',ledger[0]['calls']['3'])
        p[self.days[i+1]]=33
        settle(ledger[0],self.days,p)
        self.assertEqual(ledger[0]['calls']['1']['last'],e['base'])
        self.assertTrue(all('end' in a for a in ledger[0]['calls'].values()))

    def test_date_gap_pauses_settlement(self):
        e=deepcopy(self.settled[0])
        e['calls']={'5':{'side':1}}
        p=self.etfs[e['code']].copy()
        del p[self.days[self.days.index(e['day'])+3]]
        settle(e,self.days,p)
        self.assertNotIn('end',e['calls']['5'])

if __name__=='__main__':unittest.main(verbosity=2)
