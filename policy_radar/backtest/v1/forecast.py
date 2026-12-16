"""按自然日衰减，按沪深 300 实际日线计数到期。"""
from engine import INDEX, SECTORS, THRESHOLD, VERSION, WINDOW

CALL = {1: "偏涨", -1: "偏跌", 0: "暂不判断"}


def price_context(quotes, code, today):
    etf, index = quotes[code], quotes[INDEX]
    p, b = etf["prices"], index["prices"]
    dates = sorted(d for d in b if d <= today)
    result = dict(vendor=etf.get("vendor",""), url=etf.get("url",""), asof=max(p,default=""),
                  code=code, close=None, move=None, market=None, series=[], error="")
    if len(dates) >= 21 and all(d in p for d in dates[-21:]):
        last = dates[-1]
        result.update(close=p[last], move=round(100*(p[last]/p[dates[-6]]-1), 3),
                      market=round(100*(b[last]/b[dates[-6]]-1), 3),
                      series=[[d,p[d],b[d]] for d in dates[-21:]])
    if etf["error"] or index["error"]:
        result["error"] = "行情更新失败，仅展示已有数据。"
    elif result["close"] is None or max(p) != dates[-1]:
        result["error"] = "板块与沪深 300 日线不全或日期不一致。"
    elif dates[-1] != today:
        result["error"] = "当日收盘价尚不可用，休市或行情滞后时暂停判断。"
    return result


def signal(sector, docs, prices, source_error=""):
    evidence = [(d, h) for d in docs for h in d["hits"] if h["sector"] == sector and 0 <= d["age"] < WINDOW]
    active = [(d, h) for d,h in evidence if h["score"]]
    score = round(sum(h["score"] for d,h in active), 4)
    gross = sum(abs(h["score"]) for d,h in active)
    direction = 1 if score > 0 else -1
    bias = "暂无线索"
    if evidence:
        bias = "影响待定"
        signs = {h["points"] > 0 for d,h in evidence if h["points"]}
        if len(signs) > 1:
            bias = "多空并存"
        elif signs:
            bias = "偏正面" if True in signs else "偏负面"
    reason = source_error or prices["error"]
    if not reason:
        if not evidence:
            reason = "近 14 天没有识别出与该板块相关的政策条款。"
        elif not active:
            reason = "只有讨论、待核实或影响不明的条款，缺少可计分的正式措施。"
        elif abs(score) < .6 * gross:
            reason = "正负因素相互抵消，净分不足总绝对分的 60%。"
        elif abs(score) < THRESHOLD:
            reason = "时效与受益范围折算后，政策净分未达到 ±0.75 的方向门槛。"
        elif not any(h["direct"] and h["score"]*direction > 0 for d,h in active):
            reason = "只找到间接传导，尚缺直接影响这个板块的正式措施。"
        elif direction*(prices["move"]-prices["market"]) >= 4:
            reason = "近 5 日已沿政策方向相对大盘移动至少 4 个百分点，可能已提前反映。"
        elif direction*(prices["move"]-prices["market"]) <= -3:
            reason = "近 5 日相对大盘逆向移动至少 3 个百分点，市场走势与政策方向冲突。"
        elif direction*prices["market"] <= -3:
            reason = "沪深 300 近 5 日逆向波动至少 3%，大盘风险可能盖过政策影响。"
    call = 0 if reason else direction
    if call:
        top = max((h for _,h in active), key=lambda h:direction*h["score"])
        reason = (f'主要依据为{top["label"]}。{top["why"].split("。")[0]}。'
                  f'近 5 日与沪深 300 的涨跌幅相差 {abs(prices["move"]-prices["market"]):.1f} 个百分点，未触发暂停条件。')
    return dict(sector=sector, score=score, bias=bias, call=CALL[call], direction=call, reason=reason,
                count=len(evidence), used=len(active), ids=[d["id"] for d,h in active], **prices)


def settle(history, market):
    """缺哪一天就等待，不将缺失、停牌或尚未到期算作下跌。已结算记录冻结。"""
    dates = sorted(market[INDEX]["prices"])
    for item in history:
        if item.get("end") or not item["direction"] or item["day"] not in dates:
            continue
        i = dates.index(item["day"])
        span = dates[i:i+6]
        prices = market[item["code"]]["prices"]
        if len(span) == 6 and all(d in prices for d in span):
            final = prices[span[-1]]
            item.update(end=span[-1], last=final, actual=round(100*(final/item["base"]-1),4),
                        hit=(final - item["base"])*item["direction"] > 0)


def record(history, rows, docs, market, now):
    today = now.date().isoformat()
    frozen = {(r["day"],r["sector"]) for r in history}
    for row in rows:
        if (today,row["sector"]) in frozen or row["error"] or not row["direction"]:
            continue
        history.append(dict(day=today, at=now.isoformat(timespec="seconds"), version=VERSION,
                            sector=row["sector"], code=row["code"], base=row["close"], score=row["score"],
                            direction=row["direction"], call=row["call"], reason=row["reason"],
                            references=[dict(id=d["id"],title=d["title"],url=d["url"],date=d["date"],
                                             hit=next(h for h in d["hits"] if h["sector"]==row["sector"]))
                                        for d in docs if d["id"] in row["ids"]]))
    settle(history,market)


def report(docs, market, feeds, now):
    today = now.date().isoformat()
    if any(x["error"] or x.get("checked","")[:10] != today for x in feeds) or not feeds:
        warning = "有政策栏目抓取失败或尚未更新，等待补采。"
    elif any(d["error"] and d["age"]<WINDOW for d in docs):
        warning = "近期文件正文有缺失，等待核对原文。"
    else:
        warning = ""
    rows = [signal(s,docs,price_context(market,c,today),warning) for s,c in SECTORS.items()]
    rows.sort(key=lambda r:(bool(r["direction"]),abs(r["score"]),r["count"]),reverse=True)
    return rows, warning
