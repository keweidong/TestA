"""Valuation is conditional on explicit assumptions, separate from market indicators."""
from __future__ import annotations

from datetime import date, timedelta
from math import floor
from statistics import mean

from sources import day, number


def growth(current, previous):
    if current is not None and previous is not None and previous > 0:
        return 100 * (current / previous - 1)


def rolling(rows, key):
    """Year-to-date + previous FY - previous YTD. Never annualise a single quarter."""
    period = max(rows)
    current = number(rows[period].get(key))
    if period.endswith("-12-31") or current is None:
        return current
    year = int(period[:4]) - 1
    annual = number(rows.get(f"{year}-12-31", {}).get(key))
    prior = number(rows.get(str(year) + period[4:], {}).get(key))
    if annual is not None and prior is not None:
        return current + annual - prior


def quantile(ordered, p):
    z = p * (len(ordered) - 1)
    n = floor(z)
    return ordered[n] + (z - n) * (ordered[min(n + 1, len(ordered)-1)] - ordered[n])


def relative(hist, bank, earnings, book):
    """Use positive published multiples only. Price range cannot drive the DDM."""
    key, anchor = ("PB_MRQ", book) if bank else ("PE_TTM", earnings)
    end = date.fromisoformat(day(hist[0]["TRADE_DATE"]))
    start = end.replace(day=28) if end.month == 2 and end.day == 29 else end
    start = start.replace(year=end.year - 5).isoformat()
    rows = [(day(r["TRADE_DATE"]), number(r.get(key))) for r in hist if day(r["TRADE_DATE"]) > start]
    seq = [(d, v) for d, v in rows if v is not None and v > 0]
    if len(seq) < 120 or not anchor or anchor <= 0 or not rows[0][1] or rows[0][1] <= 0:
        return None
    xs = sorted(v for d, v in seq)
    rates = [quantile(xs, p) for p in (0.25, 0.5, 0.75)]
    return dict(metric="PB" if bank else "PE (TTM)", n=len(xs), total=len(rows),
                start=seq[-1][0], now=rows[0][1], anchor=anchor, multiples=rates,
                levels=[v * anchor for v in rates],
                rank=100 * sum(v <= rows[0][1] for v in xs) / len(xs),
                trend=list(reversed(seq[::5])))


def pb_value(book, roe, cost, g):
    """ROE, required return and growth are percentages."""
    if not (book > 0 and 0 <= g < cost and g < roe):
        raise ValueError("净资产须为正，长期增速须低于股权成本及可持续 ROE")
    return book * (roe - g) / (cost - g)


def ddm(eps, growth_pct, payout, cost, g, mature_roe):
    if not (eps > 0 and growth_pct > -100 and 0 < payout <= 100 and 0 <= g < cost and g < mature_roe):
        raise ValueError("需正盈利、有效派息率，永续增速须低于股权成本及成熟期 ROE")
    ratio = (1 + growth_pct/100) / (1 + cost/100)
    pv = sum(eps * ratio**i * payout/100 for i in range(1, 6))
    terminal = eps * ratio**5 * (1 + g/100) * (1 - g/mature_roe) / ((cost - g)/100)
    return pv + terminal, terminal


def implied_growth(price, eps, payout, k, g, roe):
    left, right = -60, 100
    def f(x):
        return ddm(eps, x, payout, k, g, roe)[0]
    if not f(left) <= price <= f(right):
        return None
    for _ in range(60):
        mid = (left + right) / 2
        if f(mid) > price:
            right = mid
        else:
            left = mid
    return (left + right)/2


def dividends(records, trade, today, rows):
    """Cash is yuan per ten shares upstream. Historical yield and annual payout differ."""
    events = []
    for rec in records:
        ex = day(rec.get("EX_DIVIDEND_DATE"))
        notice = day(rec.get("NOTICE_DATE") or rec.get("PLAN_NOTICE_DATE"))
        amount = number(rec.get("PRETAX_BONUS_RMB"))
        if (rec.get("ASSIGN_PROGRESS") != "实施分配" or not ex or not notice or notice > today
                or amount is None or amount <= 0):
            continue
        events.append(dict(ex=ex, record=day(rec.get("EQUITY_RECORD_DATE")), amount=amount / 10,
                           fy=day(rec.get("REPORT_DATE"))[:4], notice=notice,
                           bonus=number(rec.get("BONUS_IT_RATIO")) or 0))
    start = (date.fromisoformat(trade) - timedelta(days=365)).isoformat()
    paid = [e for e in events if start < e["ex"] <= trade]
    cash = sum(e["amount"] for e in paid) if paid and not any(e["bonus"] for e in paid) else None
    payout, fiscal = None, None
    for period in sorted(rows, reverse=True):
        if not period.endswith("-12-31"):
            continue
        eps = number(rows[period].get("EPSJB"))
        annual = [e for e in events if e["fy"] == period[:4] and e["ex"] <= trade]
        if not annual or not eps or eps <= 0 or any(e["bonus"] for e in annual):
            continue
        # Require a completed year-end cash distribution. Otherwise avoid using a
        # partial fiscal year's dividend sum as if it were complete.
        if not any(day(r.get("REPORT_DATE")) == period and day(r.get("EX_DIVIDEND_DATE")) in
                   {e["ex"] for e in annual} for r in records):
            continue
        payout = 100 * sum(e["amount"] for e in annual) / eps
        fiscal = period[:4]
        break
    return dict(annual_payout=payout, fiscal=fiscal, cash_paid=cash,
                upcoming=[e for e in events if e["ex"] > trade], recent=paid)


def model(inputs, params, override, notes):
    bank = inputs["bank"]
    price, eps, book = inputs["price"], inputs["eps"], inputs["book"]
    if not eps or eps <= 0:
        notes.append("缺少同口径的正滚动收益，暂停基本面估值。")
        return
    if bank and (not inputs["roe"] or inputs["roe"] <= 0):
        notes.append("没有可用的普通股 ROE，暂停银行估值。")
        return
    pay = override.get("payout_pct", inputs["dividends"]["annual_payout"])
    if not bank and (not pay or not 0 < pay <= 100):
        notes.append("无有效完整年度派息率或超过 100%，不采用股利折现。")
        return
    cases = []
    for i in range(3):
        k, g = [params[key][i] for key in ("cost_pct", "perpetual_growth_pct")]
        if bank:
            roe = (override["roe_pct"][i] if "roe_pct" in override
                   else inputs["roe"] * params["roe_retained_pct"][i] / 100)
            value = pb_value(book, roe, k, g)
            cases.append(dict(k=k, g=g, driver=roe, value=value, multiple=value/book))
        else:
            x, r = params["eps_growth_pct"][i], params["mature_roe_pct"][i]
            value, tv = ddm(eps, x, pay, k, g, r)
            cases.append(dict(k=k, g=g, driver=x, value=value, mature=r, pay=pay,
                              terminal_pct=100 * tv/value, multiple=value/eps))
    if not cases[0]["value"] <= cases[1]["value"] <= cases[2]["value"]:
        raise ValueError("三档情景的结果没有按从低到高排列")
    base = cases[1]
    if bank:
        implied = base["g"] + price / book * (base["k"] - base["g"])
    else:
        implied = implied_growth(price, eps, pay, base["k"], base["g"], base["mature"])
    return dict(cases=cases, gap=growth(base["value"], price), implied=implied,
                customized=bool(override), fixed_pay="payout_pct" in override,
                fixed_roe="roe_pct" in override, assumptions=params)


def analyse_value(data, hist, today, code, settings, notes):
    q = hist[0]
    trade, price = day(q["TRADE_DATE"]), number(q["CLOSE_PRICE"])
    rows = {day(r["REPORT_DATE"]): r for r in data.get("财报", [])
            if day(r.get("REPORT_DATE")) and day(r["REPORT_DATE"]) <= today
            and day(r.get("NOTICE_DATE")) and day(r["NOTICE_DATE"]) <= today}
    if not rows:
        raise ValueError("缺少可核实公告日期的财报")
    period = max(rows)
    r = rows[period]
    bank = r["ORG_TYPE"] == "银行" or "银行" in str(q.get("BOARD_NAME", ""))
    shares = number(q.get("TOTAL_SHARES"))
    profit = rolling(rows, "PARENTNETPROFIT")
    book = number(r.get("BPS"))
    # Banks may pay holders of other equity instruments first. Use ordinary-share EPS.
    basic = rolling(rows, "EPSJB")
    eps = basic if bank else (profit / shares if profit is not None and shares and shares > 0 else None)
    prior = str(int(period[:4]) - 1) + period[4:]
    prev_book = number(rows.get(prior, {}).get("BPS"))
    roe = 100 * eps / mean([book, prev_book]) if (eps is not None and
            (book or 0) > 0 and (prev_book or 0) > 0) else None
    div = dividends(data.get("分红", []), trade, today, rows)
    info = dict(price=price, bank=bank, period=period, notice=day(r["NOTICE_DATE"]),
                eps=eps, basic=basic, profit=profit, shares=shares, book=book, prev_book=prev_book,
                roe=roe, dividends=div, org=r.get("ORG_TYPE"))
    if trade < info["notice"]:
        notes.append("最新财报晚于最近收盘，市场价格可能尚未反映新信息。")
    if div["upcoming"]:
        for e in div["upcoming"]:
            amount = f'{e["amount"]:.6f}'.rstrip("0")
            if len(amount.split(".")[-1]) < 2:
                amount = f'{e["amount"]:.2f}'
            registration = e["record"] + " 股权登记，" if e["record"] else ""
            notes.append(f'{registration}{e["ex"]} 除息，每股现金红利 {amount} 元（税前）。留意除息价差。')
    cfg = settings["overrides"].get(code, {})
    params = {**settings["bank" if bank else "dividend"], **cfg}
    skip = None
    if (date.fromisoformat(today)-date.fromisoformat(period)).days > 205:
        skip = "财报期末已超过 205 天"
    if (date.fromisoformat(today)-date.fromisoformat(trade)).days > 12:
        skip = "最近收盘已超过 12 天"
    if not bank and (r.get("ORG_TYPE") in ("证券", "保险") or
                     any(n in str(q.get("BOARD_NAME")) for n in ("证券", "保险", "多元金融"))):
        skip = "券商、保险等需行业专用模型"
    if not bank and eps and eps > 0 and basic and abs(basic / eps - 1) > .15:
        skip = "当前股本折算与基本每股收益偏离超过 15%，请核对股本和特殊权益"
    if bank and book and book > 0 and number(q.get("PB_MRQ")) and trade >= info["notice"]:
        if abs(price / book / float(q["PB_MRQ"]) - 1) > .1:
            skip = "银行净资产与市净率口径差异过大"
    if any(event["bonus"] and event["ex"] > period for event in div["recent"]):
        skip = "报告期后发生送转股"
    try:
        result = None if skip else model(info, params, cfg, notes)
    except ValueError as err:
        skip, result = str(err), None
    if skip:
        notes.append(skip + "，暂停基本面估值。")
    return info, result, relative(hist, bank, eps, book) if not skip else None, rows
