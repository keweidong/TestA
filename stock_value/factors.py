"""Map observations to rows with dates, provenance and units. Percentages use % points."""
from __future__ import annotations

import math
import re
from datetime import date, timedelta
from statistics import mean, stdev

from sources import day, number
from valuation import analyse_value, growth


def ensure_series(bars, cutoff):
    chosen = [r for r in bars if day(r.get("TRADE_DATE")) and day(r["TRADE_DATE"]) <= cutoff]
    chosen.sort(key=lambda r: r["TRADE_DATE"], reverse=True)
    if not chosen or not (number(chosen[0].get("CLOSE_PRICE")) or 0) > 0:
        raise ValueError("无有效收盘行情")
    dates = [day(r["TRADE_DATE"]) for r in chosen]
    if len(dates) != len(set(dates)):
        raise ValueError("行情含重复交易日")
    return chosen


def change(series, days, n):
    if len(days) > n and all(d in series for d in (days[0], days[n])):
        return growth(series[days[0]][0], series[days[n]][0])


def diff(a, b):
    if a is not None and b is not None:
        return a - b


def pct(rates, n):
    if len(rates) >= n and all(v is not None and v > -100 for v in rates[:n]):
        return 100 * (math.prod(1 + v/100 for v in rates[:n]) - 1)


class Table:
    def __init__(self):
        self.rows = []

    def add(self, group, label, val, unit, when, source, digits=2):
        self.rows.append([group, label, number(val), unit, when, source, digits])


def environment(t, shared, today, cutoff):
    tag = "宏观与政策"
    for source, label, key, field, unit in [
            ("制造业PMI", "制造业 PMI", "MAKE_INDEX", "REPORT_DATE", ""),
            ("CPI", "全国 CPI 同比", "NATIONAL_SAME", "REPORT_DATE", "%"),
            ("货币供应", "M2 同比", "BASIC_CURRENCY_SAME", "REPORT_DATE", "%"),
            ("货币供应", "M1 同比", "CURRENCY_SAME", "REPORT_DATE", "%"),
            ("国债收益率", "中国 10 年期国债", "EMM00166466", "SOLAR_DATE", "%"),
            ("国债收益率", "美国 10 年期国债", "EMG00001310", "SOLAR_DATE", "%"),
            ("LPR", "1 年期 LPR", "LPR1Y", "TRADE_DATE", "%"),
            ("LPR", "5 年期以上 LPR", "LPR5Y", "TRADE_DATE", "%")]:
        for r in shared.get(source, []):
            d = day(r.get(field))
            if d and d <= today and number(r.get(key)) is not None:
                t.add(tag, label, r[key], unit, d[:7] if field == "REPORT_DATE" else d,
                      source, 4 if field == "SOLAR_DATE" else 2)
                break
    b = shared.get("市场广度")
    if b and b["date"] <= cutoff:
        total = sum(b[k] for k in ("上涨", "下跌", "平盘"))
        if total > 0:
            t.add("市场情绪", "上涨家数占比", 100*b["上涨"]/total, "%", b["date"], "市场广度")
        for k in ("上涨", "下跌", "平盘", "涨停", "跌停"):
            t.add("市场情绪", k+"家数", b[k], "家", b["date"], "市场广度", 0)
    for key, name in [("hkHSI", "恒生指数"), ("us.INX", "标普 500"), ("us.IXIC", "纳斯达克综合")]:
        d, val = shared.get("海外行情", {}).get(key, ("", None))
        if d and d <= today:
            t.add("海外市场", name+"涨跌", val, "%", d, "海外行情")


def technical(t, data, shared, hist, notes, trade):
    q = hist[0]
    days = [day(r["TRADE_DATE"]) for r in hist[:90]]
    rates = [number(r.get("CHANGE_RATE")) for r in hist[:90]]
    daily = data.get("日线核对", {})
    quote = daily.get(trade)
    verified = False
    if quote and abs(quote[0] - float(q["CLOSE_PRICE"])) > 0.011:
        raise ValueError(f"{trade} 两个来源的收盘价不一致，请稍后重试")
    if not quote:
        notes.append("未取得同日第二来源收盘价，暂用东方财富。")
    else:
        verified = True
    name = "走势与量能"
    for n in (1, 5, 20, 60):
        t.add(name, f"个股 {n} 日涨跌", pct(rates, n), "%", trade, "行情估值")
    if pct(rates, 20) is not None:
        t.add(name, "20 日日波动率", stdev(rates[:20]), "%", trade, "行情估值")
    # Chain published change rates, using their exchange ex-rights reference prices.
    if pct(rates, 59) is not None:
        levels = [1.]
        for v in rates[:59]:
            levels.append(levels[-1] / (1 + v/100))
        t.add(name, "偏离 20 日均线", growth(1, mean(levels[:20])), "%", trade, "行情估值")
        t.add(name, "距 60 日最高收盘", growth(1, max(levels)), "%", trade, "行情估值")
    volumes = [daily.get(d, [None, None])[1] for d in days[:21]]
    if len(volumes) == 21 and all(v and v > 0 for v in volumes):
        t.add(name, "成交量 / 前 20 日均量", volumes[0]/mean(volumes[1:]), "倍", trade, "日线核对")
    free = number(q.get("FREE_SHARES_A"))
    if free and free > 0 and quote and quote[1] is not None:
        t.add(name, "流通 A 股换手", 100*quote[1]/free, "%", trade, "日线核对")
    market, sector = shared.get("沪深300", {}), data.get("行业", {})
    if sector and trade not in sector:
        notes.append("行业指数与收盘日未对齐，行业相对强弱留空。")
    rel = {}
    for n in (5, 20):
        m, s = change(market, days, n), change(sector, days, n)
        x, y = diff(s, m), diff(pct(rates, n), s)
        rel[n] = y
        for label, val, unit, source in [
                ("沪深300", m, "%", "沪深300"), ("行业", s, "%", "行业"),
                ("行业较大盘", x, " 个百分点", "行业"), ("个股较行业", y, " 个百分点", "行业")]:
            t.add("市场与行业", f"{label} {n} 日", val, unit, trade, source)
    return verified, rel[20]


def finances(t, info, rows, q, trade):
    src = "财报"
    cur = rows[info["period"]]
    tag = "公司表现"
    for key, name, unit in [
            ("TOTALOPERATEREVETZ", "累计营收同比", "%"), ("PARENTNETPROFITTZ", "累计归母利润同比", "%"),
            ("KCFJCXSYJLRTZ", "累计扣非利润同比", "%"), ("DJD_DPNP_YOY", "单季归母利润同比", "%"),
            ("ROEJQ", "报告期加权 ROE", "%"), ("EPSJB", "累计基本 EPS", "元"),
            ("BPS", "每股净资产", "元")]:
        t.add(tag, name, cur.get(key), unit, info["period"], src)
    t.add(tag, "滚动归母净利润", info["profit"]/1e8 if info["profit"] is not None else None, "亿", info["period"], src)
    t.add(tag, "滚动每股收益（估值用）", info["eps"], "元", info["period"], src, 3)
    t.add(tag, "近四季 ROE 估算", info["roe"], "%", info["period"], src)
    if info["bank"]:
        metrics = [("NONPERLOAN", "不良贷款率", "%"), ("BLDKBBL", "拨备覆盖率", "%"),
                   ("NET_INTEREST_MARGIN", "净息差", "%"), ("HXYJBCZL", "核心一级资本充足率", "%")]
    else:
        metrics = [("XSMLL", "毛利率", "%"), ("XSJLL", "净利率", "%"), ("ZCFZL", "资产负债率", "%"),
                   ("ROIC", "投入资本回报率", "%"), ("MGJYXJJE", "每股经营现金流", "元"),
                   ("CHZZTS", "存货周转天数", "天")]
    for key, name, unit in metrics:
        t.add(tag, name, cur.get(key), unit, info["period"], src)
    t.add("定价与分红", "行情滚动市盈率", q.get("PE_TTM"), "倍", trade, "行情估值")
    t.add("定价与分红", "市净率", q.get("PB_MRQ"), "倍", trade, "行情估值")
    cash = info["dividends"]["cash_paid"]
    if cash is not None:
        t.add("定价与分红", "近 365 天除息合计", cash, "元", trade, "分红", 3)
        t.add("定价与分红", "近 365 天税前股息率", 100*cash/info["price"], "%", trade, "分红")
    dividend = info["dividends"]
    if dividend["fiscal"]:
        t.add("定价与分红", "全年现金派息率", dividend["annual_payout"], "%", dividend["fiscal"], "分红")
    return {k: number(cur.get(k)) for k in ("TOTALOPERATEREVETZ", "PARENTNETPROFITTZ", "DJD_DPNP_YOY",
                                            "NONPERLOAN", "NET_INTEREST_MARGIN", "XSMLL")}


def flows(t, data, trade, today):
    tag = "资金与持股"
    flow = sorted(r for r in data.get("资金流", []) if r[0] and r[0] <= trade)
    if flow:
        d, money, ratio = flow[-1]
        t.add(tag, "大单及超大单净额", money/1e8, "亿", d, "资金流")
        t.add(tag, "净额占成交额", ratio, "%", d, "资金流")
        if len(flow) == 5:
            t.add(tag, "5 日累计大单净额", sum(r[1] for r in flow)/1e8, "亿", d, "资金流")
    margin = [r for r in data.get("融资融券", []) if day(r.get("DATE")) and day(r["DATE"]) <= trade]
    if margin:
        d, bal = day(margin[0]["DATE"]), number(margin[0].get("RZYE"))
        if bal is not None:
            t.add(tag, "融资余额", bal/1e8, "亿", d, "融资融券")
        if len(margin) > 5:
            t.add(tag, "融资余额 5 日变化", growth(bal, number(margin[5].get("RZYE"))), "%", d, "融资融券")
    for h in data.get("股东户数", []):
        if day(h.get("HOLD_NOTICE_DATE")) and day(h["HOLD_NOTICE_DATE"]) <= today:
            d = day(h["END_DATE"])
            t.add(tag, "股东户数", h.get("HOLDER_NUM"), "户", d, "股东户数", 0)
            t.add(tag, "户数较上次变化", h.get("HOLDER_NUM_RATIO"), "%", d, "股东户数")
            break


def expectations(t, data, today, previous):
    forecast = data.get("盈利预期", [{}])[0]
    predictions = {}
    for i in (1, 2, 3, 4):
        if forecast.get(f"YEAR_MARK{i}") == "E":
            year, eps = str(forecast.get(f"YEAR{i}")), number(forecast.get(f"EPS{i}"))
            if eps is not None:
                predictions[year] = eps
                t.add("盈利预期", year+" 年机构预估 EPS", eps, "元", today, "盈利预期", 3)
                before = previous.get("forecast", {}).get(year)
                if before and before > 0:
                    t.add("盈利预期", year+" 年 EPS 较上次采集", growth(eps, before), "%", today, "盈利预期")
    if forecast:
        t.add("盈利预期", "评级机构数", forecast.get("RATING_ORG_NUM"), "家", today, "盈利预期", 0)
    return predictions


def events(t, stock, shared, now):
    result = {}
    for key in ("公司公告", "相关资讯", "政策"):
        items = [item for item in (shared if key == "政策" else stock).get(key, [])
                 if day(item[0]) and item[0] <= now[:16]]
        result[key] = items
        if items and key != "政策":
            start = (date.fromisoformat(now[:10])-timedelta(days=6)).isoformat()
            recent = [item for item in items if item[0] >= start]
            t.add("事件样本", key+"近 7 日样本", len(recent), "条", now[:10], key, 0)
            flags = sum(bool(re.search("减持|处罚|诉讼|违约|立案|问询|事故|退市|停牌|亏损|质押", row[1])) for row in recent)
            t.add("事件样本", key+"风险词命中", flags, "条", now[:10], key, 0)
    return result


def compile_stock(code, feeds, common, sector, now, settings, previous=None):
    data, shared = feeds.values, common.values
    today = now.date().isoformat()
    # Before close use the previous finished session. Other feeds are as of collection.
    cutoff = today if now.hour >= 15 else (now.date()-timedelta(days=1)).isoformat()
    hist = ensure_series(data.get("行情估值", []), cutoff)
    if any(r["SECURITY_CODE"] != code for r in hist):
        raise ValueError("行情代码不匹配")
    q, notes, t = hist[0], [], Table()
    trade = day(q["TRADE_DATE"])
    checks = [d for key in (shared.get("沪深300", {}), data.get("日线核对", {})) for d in key if d <= cutoff]
    if checks and trade < max(checks):
        raise ValueError(f"个股估值行情止于 {trade}，晚于该日的行情已可见。可能停牌或更新滞后，请核实。")
    if trade != today:
        notes.append(f"本次使用 {trade} 收盘价，留意休市、停牌或行情延迟。")
    info, value, relative, reports = analyse_value(data, hist, today, code, settings, notes)
    checked, strength = technical(t, data, shared, hist, notes, trade)
    summary = finances(t, info, reports, q, trade)
    flows(t, data, trade, today)
    previous = previous or {}
    predictions = expectations(t, data, today, previous)
    environment(t, shared, today, cutoff)
    items = events(t, data, shared, now.isoformat(sep=" "))
    prior = None
    if previous:
        old = previous.get("model")
        prior = dict(asof=previous["asof"], trade=previous["trade"], price=previous["info"]["price"],
                     value=old["cases"][1]["value"] if old else None,
                     new_reports=sum(bool(x[0] > previous["asof"][:16]) for x in items["公司公告"]))
    return dict(code=code, name=q["SECURITY_NAME_ABBR"], industry=q["BOARD_NAME"], sector=sector,
                trade=trade, asof=now.replace(tzinfo=None).isoformat(sep=" ", timespec="seconds"),
                change=number(q["CHANGE_RATE"]), info=info, model=value, relative=relative,
                notes=notes, factors=t.rows, summary=summary, strength=strength, prior=prior,
                checked=checked, forecast=predictions, events=items,
                errors={**common.errors, **feeds.errors}, sources={**common.links, **feeds.links})
