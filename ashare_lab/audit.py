from common import *
import gzip, csv,math
from evaluate import readjson
def audit():
    db=connect(DB,True)
    s=db.sql('select * from securities order by sid').df()
    c=db.sql('select * from calendar order by tid').df()
    build=readjson(REPORT/'build.json')
    assert len(c)==len(set(c.trade_date)) and c.trade_date.is_monotonic_increasing
    checks={}
    for table in ['bars','factors','outcomes']:
        total,unique=db.sql(f'select count(*), count(distinct sid*4096+tid) from {table}').fetchone()
        assert total==unique
        checks[table]=total
    assert checks['bars']==checks['outcomes']==s.bar_count.sum()
    # Check that all t+5 targets match the endpoint price, and all unknown labels remain null.
    q="""select count(*) from outcomes o join bars b using(sid,tid)
      left join bars e on e.sid=b.sid and e.tid=b.tid+5
      where o.up5 is not null and (e.adj_close is null or (o.up5=1)<>(e.adj_close>b.adj_close))"""
    mismatches=db.sql(q).fetchone()[0]
    checks['target_mismatches']=mismatches
    assert not mismatches
    checks['totals']=db.sql("""select exchange, list_status, count(*) as symbols, count(*) filter (bar_count>0) as present,
                  sum(bar_count)::INTEGER as bars from securities group by 1,2 order by 1,2""").df().to_dict("records")
    checks['last_day']=db.sql('select count(*) from bars where tid=(select max(tid) from calendar)').fetchone()[0]
    checks['unknown_ends']=db.sql("select count(*) from outcomes where up5 is null").fetchone()[0]
    checks['stock_gaps']=db.sql("""select sum(t1-t0+1-n) from (select min(tid) t0,max(tid) t1,count(*) n from bars group by sid)""").fetchone()[0]
    refs=[]
    for p in sorted((RAW/'date').glob('*.csv.gz'))+[RAW/'day.csv']:
        d=pd.read_csv(p,usecols=['symbol','trade_date','close'],dtype={'trade_date':str})
        refs.append(d)
    if refs:
        ref=pd.concat(refs).drop_duplicates(['symbol','trade_date'])
        ref['trade_date']=pd.to_datetime(ref.trade_date,format='%Y%m%d')
        db.register('ref',ref)
        summary=db.sql("""select r.trade_date, count(*) n, count(b.close_px) as "matched",
              count(*) filter(where abs(b.close_px-r.close)>.0051) mismatched
              from ref r join securities s using(symbol) join calendar c on c.trade_date=r.trade_date
              left join bars b on b.tid=c.tid and b.sid=s.sid group by 1 order by 1""").df()
        summary.to_csv(REPORT/'price_checks.csv',index=False,encoding='utf-8-sig')
        checks['source_crosscheck']={k:int(summary[k].sum()) for k in ['n','matched','mismatched']}
        checks['source_crosscheck']['days']=len(summary)
    prior=ROOT.parent/'stock_probability'/'cmb_2016_2025.csv'
    if prior.exists():
        cmp=pd.read_csv(prior,parse_dates=['date']).set_index('date')
        m=db.sql("select trade_date,adj_close from daily where symbol='600036.SH' order by trade_date").df().set_index('trade_date')
        paired=cmp.join(m.rename(columns={'adj_close':'new'}),how='inner')
        a=paired.adj_close.shift(-5)/paired.adj_close-1
        b=paired.new.shift(-5)/paired.new-1
        checks['cmb_overlapping_days']=len(paired)-5
        checks['cmb_label_agreement']=float(((a>0)==(b>0)).iloc[:-5].mean())
    db.close()
    dump(REPORT/'audit.json',checks)
    print(checks)
if __name__=='__main__':audit()
