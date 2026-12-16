"""Sanity checks on the frozen Dec 2026 data set and its replay, including separate quotes."""
import unittest
from replay import *
from forecast import report

class HistoricalReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {r['id']:r for r in load(MARKET/'policies.json.gz')}
        cls.a = load(OUT/'audit.json')
        cls.full = read(OUT/'all_days.csv')
        cls.events = read(OUT/'calls.csv')
        cls.scenarios = read(OUT/'scenarios.csv')
        cls.cal, cls.markets, _ = load_prices()

    def test_unchanged_model(self):
        for name,expected in {
            'engine':'C39C8D844857417298895B7A9B28EDE2D858F8B96E22F261AF749E3D708E76FA',
            'forecast':'B85667ACF679C07A95F634B402400638C7456B8478148BAFDD12B940BD602A34',
            'sources':'50769D811B7BFD747396672DABB015391080FC2159144C09122015F881F51DB1'
        }.items():
            self.assertEqual(hashlib.sha256((HOME/'v1'/(name+'.py')).read_bytes()).hexdigest().upper(),expected)

    def test_sources(self):
        self.assertEqual(len(self.docs),3123)
        self.assertEqual({r['source'] for r in self.docs.values()},set(src.FEEDS)-{'商务部'})
        self.assertFalse(any(r['error'] for r in read(MARKET/'index_pages.csv')))
        self.assertEqual(sum(bool(r['error']) for r in self.docs.values()),42)
        for doc in self.docs.values():
            self.assertTrue(START<=doc['date']<=END)
            self.assertEqual(doc['id'],src.identity(doc['url']))
            self.assertEqual(bool(doc['error']),not bool(doc['body']))
            self.assertEqual(doc['sha256'],hashlib.sha256(doc['body'].encode()).hexdigest())
        for location,field in [('prices_sources.csv','hash'),('crosscheck/sources.csv','sha')]:
            srcfile=MARKET/location
            for row in read(srcfile):
                p=srcfile.parent/(row['code']+'.csv')
                self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),row[field])

    def test_trading_days(self):
        self.assertEqual(self.cal[-1],END)
        self.assertEqual(len(self.full),len([d for d in self.cal if d>=WINDOW_START])*18)
        self.assertEqual(len({(r['day'],r['sector']) for r in self.full}),len(self.full))
        n=0
        for r in self.full:
            i=self.cal.index(r['day'])
            px=self.markets[0][r['code']]['prices']
            valid=i+5<len(self.cal) and self.cal[i-20] in px
            self.assertEqual(r['valid']=='True',valid)
            if valid:
                self.assertEqual(r['end'],self.cal[i+5])
                n+=1
            if not valid or r['direction']=='0':
                self.assertEqual(r['hit'],'')
        self.assertEqual(n,21469)
        self.assertEqual(sum(self.a['status'].values()),n)
        self.assertEqual([r for r in self.full if r['hit']],self.events)

    def test_vintage(self):
        last={}
        seen=set()
        global_end=''
        for r in self.scenarios:
            self.assertGreater(r['end'],r['day'])
            for i in r['ids'].split('|'):
                doc=self.docs[i]
                age=(date.fromisoformat(r['day'])-date.fromisoformat(doc['date'])).days
                self.assertTrue(0<=age<14)
                self.assertTrue(age>0 or doc.get('stamp','')[11:19]<='18:30:00')
                if r['mode']=='lag':
                    self.assertGreater(age,0)
            if r['mode']=='no_overlap':
                self.assertGreaterEqual(r['day'],last.get(r['code'],''))
                last[r['code']]=r['end']
            if r['mode']=='fixed_days':
                self.assertGreaterEqual(r['day'],global_end)
                global_end=r['end']
            if r['mode']=='first_policy':
                ids={(r['sector'],k) for k in r['direct_ids'].split('|')}
                self.assertTrue(ids-seen)
                seen.update(ids)
            if r['mode']!='skip_missing':
                self.assertFalse(r['missing'])

    def test_snapshot_report(self):
        # Independently run the daily report against all available documents on
        # every signal date plus a day with a missing policy, a thin day and a pending day.
        selected={r['day'] for r in self.events}|{self.cal[-1],self.a['first_day']}
        selected.add(next(r['day'] for r in self.full if r['status']=='正文缺口'))
        full={(r['day'],r['sector']):r for r in self.full}
        for day in sorted(selected):
            t=datetime.fromisoformat(day+'T18:30:00+08:00')
            low=(t.date()-timedelta(days=13)).isoformat()
            docs=[analyze(d,t.date(),{}) for d in self.docs.values()
                  if low<=d['date']<=day and (d['date']<day or d.get('stamp','')[11:19]<='18:30:00')]
            feeds=[{'error':'','checked':day} for _ in self.a['sources']]
            market={k:dict(error='',prices={s:x['prices'][s] for s in sorted(x['prices']) if s<=day})
                    for k,x in self.markets[0].items()}
            rows,_=report(docs,market,feeds,t)
            for r in rows:
                other=full[(day,r['sector'])]
                self.assertEqual(r['direction'],int(other['direction']))
                self.assertEqual(r['score'],float(other['score']))
                self.assertEqual(r['reason'],other['reason'])
                self.assertEqual('|'.join(r['ids']),other['ids'])

    def test_independent_close(self):
        self.assertEqual(len(read(OUT/'differences.csv')),0)
        self.assertEqual(sum(int(r['same']) for r in read(OUT/'price_check.csv')),23876)
        other={c:{r['day']:float(r['close']) for r in read(MARKET/'crosscheck'/(c+'.csv'))}
               for c in [INDEX,*SECTORS.values()]}
        self.assertEqual(self.cal,sorted(other[INDEX]))
        for r in self.events:
            start=r['day']
            c=other[r['code']]
            end=self.cal[self.cal.index(start)+5]
            self.assertEqual((c[start],c[end],end),(float(r['base']),float(r['last']),r['end']))
            self.assertEqual(r['hit']=='True',(c[end]-c[start])*int(r['direction'])>0)
            self.assertAlmostEqual(float(r['actual']),100*(c[end]/c[start]-1),4)

    def test_summaries(self):
        for s in self.a['summary']:
            rows=[r for r in self.scenarios if r['mode']==s['mode'] and
                  (s['period']=='全部' or s['period']==r['year'] or
                  (s['period']=='完整年度' and r['year']<'2026'))]
            self.assertEqual(s['n'],len(rows))
            self.assertEqual(s['hits'],sum(r['hit']=='True' for r in rows))
            self.assertEqual(s['actual_up'],sum(float(r['last'])>float(r['base']) for r in rows))
            if rows:
                self.assertAlmostEqual(s['accuracy'],s['hits']/s['n'],7)
        self.assertEqual(len(self.events),48)
        self.assertEqual(sum(r['hit']=='True' for r in self.events),19)
        shorts=[r for r in self.events if r['direction']=='-1']
        self.assertEqual(len(shorts),3)
        self.assertEqual(len({r['ids'] for r in shorts}),1)
        self.assertEqual(sum(r['flat']=='True' for r in self.events),1)
        self.assertEqual(sum(r['no_overlap']=='True' for r in self.events),22)

if __name__=='__main__':
    unittest.main(verbosity=2)
