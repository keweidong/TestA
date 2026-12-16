"""Resolve government archive redirects and mark pages with no matching policy titles."""
from channels import *

def recover(p):
    r=load(p)
    if not r['error'] or 'redirector' not in r.get('sample',''):
        return
    raw=get(r['url'])
    target=re.search(r'''window\.location\.href\s*=\s*["']([^"']+)''',raw)
    if not target:
        return
    dest=src.canonical(r['url'],target[1])
    if urlsplit(dest).hostname!='zfxxgk.nea.gov.cn':
        return
    body_one({'url':dest},retry=True)
    result=load(TEXT/(src.identity(dest)+".json.gz"))
    if result["body"]:
        result.update(url=r["url"],redirect=dest,parser="redirect+"+result["parser"])
        save(p,result)

if __name__=="__main__":
    for p in PAGES.glob("*.json.gz"):
        page=load(p)
        if page.get("error") and page['feed']=="人民银行":
            raw=get(page["url"])
            if len(html.fromstring(raw).xpath('//a[@istitle]'))>=10 and not list(src.items(page['feed'],raw,date.today())):
                page.pop("error")
                page["note"]="正常列表，本页无符合原标题筛选的文件"
                save(p,page)
    for p in sorted(TEXT.glob("*.json.gz")):
        try:
            recover(p)
        except Exception as exc:
            print(p.name,str(exc))
    print("done",flush=True)
