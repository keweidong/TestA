"""A 股政策观察。默认联网采集并生成可直接双击的本地看板。"""
import argparse
import csv
from datetime import datetime, timedelta, timezone, date
from io import StringIO
import json
import os
from pathlib import Path
import sys
import tempfile

from engine import SECTORS, INDEX, VERSION, analyze, check_review
from forecast import report, record, settle
from sources import collect, quotes

ROOT = Path(__file__).resolve().parent
CST = timezone(timedelta(hours=8))
DATA = ROOT / "data"


def load(path, default=None):
    if not path.exists() and default is not None:
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", newline="",
                                     delete=False, suffix=".tmp") as f:
        f.write(text)
    os.replace(f.name, path)


def save(path, obj):
    write(path,json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False))


def load_reviews(archive):
    result = {}
    for p in sorted((ROOT/"reviews").glob("*.json")):
        for key, entries in load(p).items():
            if key not in archive:
                continue
            if key in result or not isinstance(entries, list):
                raise ValueError(f"{p.name} 中 {key} 重复或格式错误")
            try:
                check_review(archive[key],entries)
            except (KeyError,TypeError,ValueError) as exc:
                raise ValueError(f"{p.name} 中 {key} 无法核验，{exc}") from exc
            result[key] = entries
    return result


def sync(archive, market, now):
    feeds = collect(archive, now)
    for f in feeds:
        f["checked"] = now.isoformat(timespec="seconds")
    save(DATA/"policies.json",archive)
    save(DATA/"sources.json",feeds)
    quotes(market, [INDEX, *SECTORS.values()], now)
    save(DATA/"quotes.json",market)
    return feeds


def dashboard(payload):
    text = json.dumps(payload, ensure_ascii=False, separators=(",",":"), allow_nan=False)
    text = text.replace("&",r"\u0026").replace("<",r"\u003c").replace(">",r"\u003e")
    template = (ROOT/"dashboard.html").read_text(encoding="utf-8")
    assert template.count("/*REPORT_DATA*/") == 1
    return template.replace("/*REPORT_DATA*/",text)


def summary(payload):
    rows, docs = payload["rows"],payload["docs"]
    day = payload["now"][:10]
    verdicts = [r for r in rows if r["direction"]]
    recent = sum(d["date"] == day for d in docs)
    until = max((d["date"] for d in docs),default="无")
    lines = [f"# A 股政策观察 · {day}", "",
             f'北京时间 {payload["now"][11:16]} 生成。{len(payload["feeds"])} 个栏目中 {sum(not f["error"] for f in payload["feeds"])} 个列表可读。'
             f'已收录的今日披露共 {recent} 条，库内最近披露日为 {until}。近 90 天已收录 {len(docs)} 条，含会议、公告及征求意见。',
             "", "## 未来 5 个交易日", "",
             "以代表 ETF 当日收盘至第 5 个后续交易日收盘的价格方向为目标。规则未经样本外验证，仅供研究。", ""]
    if payload["warning"]:
        lines += [payload["warning"],""]
    if not verdicts:
        lines += ["本次没有满足条件的方向判断。",""]
    for r in verdicts:
        lines += [f'### {r["sector"]} · {r["call"]}（{r["code"]}）',"",r["reason"],""]
        for d in docs:
            if d["id"] not in r["ids"]:
                continue
            h = next(h for h in d["hits"] if h["sector"] == r["sector"])
            lines += [f'- [{d["title"]}]({d["url"]})（{d["date"]}）',
                      "- "+" → ".join(h["chain"]),"- "+h["risk"],""]
    lines += ["## 各板块判断", "", "| 板块 | 代表 ETF | 政策影响 | 政策净分 | 方向 | 理由 |",
              "|---|---|---|---:|---|---|"]
    for r in rows:
        lines.append(f'| {r["sector"]} | {r["code"]} | {r["bias"]} | {r["score"]:+.2f} | {r["call"]} | {r["reason"]} |')
    lines += ["", "## 近两周的政策线索",""]
    for d in docs:
        if d["age"] >= 14 or not d["hits"]:
            continue
        lines += [f'### [{d["title"]}]({d["url"]})', "",
                  f'{d["source"]} · {d["date"]} · {d["stage"]}',""]
        for h in d["hits"]:
            sign = "正面" if h["points"]>0 else "负面" if h["points"]<0 else "影响待定"
            lines += [f'- **{h["sector"]} · {sign}**　{h["why"]}',"  ",
                      "  "+" → ".join(h["chain"]),"","  "+h["risk"],""]
    lines += ["## 数据注意事项","",
              "页面显示采集到的栏目记录，未覆盖所有部委、地方政策和附件。政策净分没有概率含义。"
              "代表 ETF 可能包含无关业务，收盘价未复权，分红和折算会影响比较。"]
    for d in docs:
        if d["error"]:
            lines.append(f'- [{d["title"]}]({d["url"]}) 未读到正文，已排除。')
    for f in payload["feeds"]:
        if f["error"]:
            lines.append(f'- {f["name"]} 更新失败，{f["error"]}')
    return "\n".join(lines)+"\n"


def history_csv(history):
    out = StringIO()
    w = csv.writer(out)
    w.writerow(["生成时间","观察日期","板块","价格代理","起始收盘","政策分","5日方向","到期日期","到期收盘","实际涨跌幅(%)","方向命中","依据ID","版本"])
    for r in history:
        w.writerow([r["at"],r["day"],r["sector"],r["code"],r["base"],r["score"],r["call"],
                    r.get("end",""),r.get("last",""),r.get("actual",""),
                    ("是" if r["hit"] else "否") if "hit" in r else "",
                    " ".join(x["id"] for x in r["references"]),r["version"]])
    return "\ufeff"+out.getvalue()


def snapshot(data_dir, payload):
    """每个有效收盘日、板块只留第一条完整观测，不回填过往日期。"""
    file = data_dir/"policy_factors.csv"
    existing = file.read_text(encoding="utf-8-sig") if file.exists() else ""
    known = {(r["date"],r["sector"]) for r in csv.DictReader(StringIO(existing))}
    day = payload["now"][:10]
    output = StringIO()
    writer = csv.writer(output)
    if not existing:
        writer.writerow(["date","sector","etf","observed_at","x_policy","x_policy_count","call","version"])
    for row in payload["rows"]:
        if (day,row["sector"]) in known or row["error"] or payload["warning"]:
            continue
        writer.writerow([day,row["sector"],row["code"],payload["now"],row["score"],
                         row["used"],row["call"],payload["version"]])
    if output.tell():
        write(file,"\ufeff"+existing.replace("\n","\r\n")+output.getvalue())


def build(now,archive,market,feeds,reviews,history,freeze):
    day=now.date().isoformat()
    ordered=sorted(archive.values(),key=lambda p:p["date"],reverse=True)
    docs=[analyze(p,now.date(),reviews) for p in ordered
          if 0 <= (now.date()-date.fromisoformat(p["date"])).days < 90]
    rows,warning=report(docs,market,feeds,now)
    if freeze:
        record(history,rows,docs,market,now)
    else:
        settle(history,market)
    payload=dict(now=now.isoformat(timespec="seconds"),version=VERSION,docs=docs,rows=rows,
                 feeds=feeds,warning=warning,history=history[::-1], preview=not freeze,
                 index=dict(vendor=market[INDEX].get("vendor",""),url=market[INDEX].get("url",""),
                            error=market[INDEX].get("error","")))
    page=dashboard(payload)
    note=summary(payload)
    if freeze:
        save(DATA/"history.json",history)
        write(ROOT/"reports"/(day+".md"),note)
        write(ROOT/"today.md",note)
        write(ROOT/"index.html",page)
        snapshot(ROOT,payload)
        write(ROOT/"history.csv",history_csv(history))
    else:
        write(ROOT/"preview.html",page)
    print(f'{day} 近90日收录 {len(docs)} 条，涉及跟踪板块 {sum(bool(d["hits"]) for d in docs)} 条，'
          f'今日披露 {sum(d["date"]==day for d in docs)} 条。')
    for r in rows:
        if r["count"] or r["error"]:
            print(f'{r["sector"]} {r["bias"]} {r["score"]:+.2f} {r["call"]} {r["reason"]}')
    if warning:
        print(warning)
    print(ROOT/("index.html" if freeze else "preview.html"))
    return payload


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--collect", action="store_true", help="只收集和列出待核对的正文，不发布")
    group.add_argument("--render", action="store_true", help="从最近缓存生成看板并记录有效判断")
    group.add_argument("--preview", action="store_true", help="用缓存预览，不写入历史判断")
    args=parser.parse_args()
    now=datetime.now(CST)
    archive=load(DATA/"policies.json",{})
    market=load(DATA/"quotes.json",{})
    original={k for k,p in archive.items() if p["body"]}
    if not args.render and not args.preview:
        feeds=sync(archive,market,now)
    else:
        feeds=load(DATA/"sources.json")
    for feed in feeds:
        if feed["error"]:
            print(feed["name"],feed["error"])
    for code,q in market.items():
        if q["error"]:
            print(code,q["error"])
    reviews=load_reviews(archive)
    pending = {k: p for k,p in archive.items() if k not in reviews and p["body"]
               and 0 <= (now.date()-date.fromisoformat(p["date"])).days < 14}
    if not args.preview:
        save(DATA/"pending.json",pending)
    if args.collect:
        new=[v for k,v in archive.items() if k not in original and v["body"]]
        print(f"新取得 {len(new)} 篇正文。")
        print(f"近14天尚无逐条研判的文件 {len(pending)} 条。")
        for key,doc in pending.items():
            print(key,doc["date"],doc["title"])
        return int(any(f["error"] for f in feeds) or any(q["error"] for q in market.values()))
    payload=build(datetime.now(CST),archive,market,feeds,reviews,load(DATA/"history.json",[]),not args.preview)
    v2_error = 0
    if not args.preview and (ROOT/"v2"/"live.py").is_file():
        from v2.live import refresh
        v2_error = refresh(datetime.fromisoformat(payload["now"]),archive,market,feeds,reviews)
    return int(bool(payload["warning"]) or any(q["error"] for q in market.values()) or bool(v2_error))


if __name__ == "__main__":
    sys.exit(main())
