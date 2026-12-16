"""Use the dated split factors and cumulative cash adjustments published by Sina."""
from collect import *
src.DOMAINS.add("finance.sina.com.cn")

def pull():
    table_out=[]
    for code in SECTORS.values():
        u=f'https://finance.sina.com.cn/realstock/company/{code}/hfq.js'
        text=get(u)
        js=json.JSONDecoder().raw_decode(text.split("=",1)[1].lstrip())[0]
        assert js["total"]==len(js["data"]) and js["data"][-1]["d"]=="1900-01-01"
        for row in js["data"]:
            if row['d']<=END:
                table_out.append(dict(code=code,day=row["d"],s=row["s"],u=row["u"],source=u))
        print(code,len(js['data']),flush=True)
    table(MARKET/"adjustments.csv",["code","day","s","u","source"],table_out)

if __name__=="__main__":pull()
