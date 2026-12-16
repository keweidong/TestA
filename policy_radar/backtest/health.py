from channels import *
import subprocess
from urllib.parse import urlencode
def query(url,form):
 p=subprocess.run([src.CURL,'-q','-sS','--max-time','14','--proto','=https','--compressed','--data',urlencode(form),'--',url],capture_output=True,timeout=17)
 if p.returncode:raise OSError(p.stderr.decode('utf8','replace')[:150])
 return p.stdout.decode("utf8","replace")
def nhparams():
 raw=get(NHSA)
 parm=re.search('var param_2464 = {(.*?)};',raw)[1]
 return {k:v.strip("'") for k,v in re.findall("([a-zA-Z0-9]+):([^,]+)",parm)}

def main():
    rows=[]
    q=None
    for start in range(46,226,45):
        url=f"https://www.nhsa.gov.cn/module/web/jpage/dataproxy.jsp?startrecord={start}&endrecord={start+44}&perpage=15"
        p=PAGES/(src.identity(url)+'.json.gz')
        if not p.exists():
            if not q:
                q=nhparams()
            time.sleep(.55)
            s=query(url,q)
            name="国家医保局"
            result=[dict(r,page=url) for r in parse_nhsa(s,name,url)]
            save(p,dict(feed=name,url=url,ts=now(),items=result,sha=hashlib.sha256(s.encode()).hexdigest()))
        rows.extend(load(p)['items'])
        if any(r['date'][:4]=="2021" for r in rows):
            break
    print(len(rows),len(set(r['url'] for r in rows)),min(r['date'] for r in rows),flush=True)
    for r in rows:
        body_one(r)
if __name__=="__main__":
    main()
