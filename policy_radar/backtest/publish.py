"""Build a self-contained, local report. Fetches no new data and never writes to the live tool."""
from replay import *

def publish():
    a=load(OUT/'audit.json')
    docs={r['id']:r for r in load(MARKET/'policies.json.gz')}
    calendar,markets,_=load_prices()
    checks=read(OUT/'verified_calls.csv')
    assert len(checks)==len(a['calls']) and all(r['matches']=='True' for r in checks)
    assert not read(OUT/'differences.csv')
    a['checked']=sum(int(r['same']) for r in read(OUT/'price_check.csv'))
    a['missing_sources']=Counter(d['source'] for d in docs.values() if d['error'])
    a['feed_links']={s:src.FEEDS[s] for s in a['sources']}
    a['n_matches']=len(set(r['id'] for r in read(OUT/'rule_matches.csv')))
    a['time_known']=sum(len(r.get('stamp',''))>=16 for r in docs.values())
    a['listing_rows']=len(read(MARKET/'listings.csv'))
    a['pending_rows']=[r for r in read(OUT/'all_days.csv') if r['valid']=='False' and r['direction']!='0']
    chinese=[]
    for r in a['calls']:
        quotes=markets[0][r['code']]['prices']
        i=calendar.index(r['day'])
        r['points']=[[d,quotes[d]] for d in calendar[i:i+6]]
        r['refs']=[]
        for k in r['ids'].split('|'):
            doc=docs[k]
            scored=analyze(doc,date.fromisoformat(r['day']),{})
            hit=next(h for h in scored['hits'] if h['sector']==r['sector'] and h['score'])
            r['refs'].append(dict(date=doc['date'],title=doc['title'],url=doc['url'],source=doc['source'],
                                  label=hit['label'],quote=hit['quote'],score=hit['score'],chain=' → '.join(hit['chain']),risk=hit['risk']))
        assert abs(sum(h['score'] for h in r['refs'])-r['score'])<.0001
        def joinrefs(field):
            return ' ｜ '.join(str(w[field]) for w in r['refs'])
        chinese.append({'判断日':r['day'],'板块':r['sector'],'代表ETF':r['code'],'预测方向':r['call'],
                        '政策净分':r['score'],'判断日收盘':r['base'],'第5个交易日':r['end'],'到期收盘':r['last'],
                        '实际涨跌幅':f"{r['actual']:.4f}%",'命中':'是' if r['hit'] else '否',
                        '同板块窗口不重叠时保留':'是' if r['no_overlap'] else '否',
                        '首次直接文件时保留':'是' if r['first_policy'] else '否','预测依据':r['reason'],
                        '发布时间所在日期':joinrefs('date'),'来源':joinrefs('source'),'政策标题':joinrefs('title'),
                        '触发片段':joinrefs('quote'),'传导推演':joinrefs('chain'),'需核实':joinrefs('risk'),
                        '原文一':r['refs'][0]['url'],'其余原文':' ｜ '.join(v['url'] for v in r['refs'][1:]),
                        '文件ID':r['ids']})
    table(OUT/'逐笔复盘.csv',list(chinese[0]),chinese)
    template=(HOME/'report_template.html').read_text(encoding='utf-8')
    assert template.count('%%AUDIT%%')==1
    js=json.dumps(a,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    (HOME/'report.html').write_text(template.replace('%%AUDIT%%',js),encoding='utf-8')
    print("Report created with",len(chinese),"settled observations.")

if __name__=='__main__':
    publish()
