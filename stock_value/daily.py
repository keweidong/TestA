"""手动更新自选股，生成离线报告。仅用 Python 标准库。"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import webbrowser

from factors import compile_stock
from sources import CN, Feeds, shared_feeds, stock_feeds, symbol

ROOT = Path(__file__).resolve().parent


def codes_from(text):
    values = []
    for line in text.splitlines():
        cleaned = line.split("#", 1)[0].strip()
        for code in re.split(r"[\s,，、;；]+", cleaned):
            if code and code not in values:
                symbol(code)
                values.append(code)
    if not values:
        raise ValueError("股票列表为空。请填写六位代码。")
    return values


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def atomic(file, text, encoding="utf-8"):
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, mode="w", delete=False, encoding=encoding, newline="") as out:
        tmp = Path(out.name)
        out.write(text)
    try:
        os.replace(tmp, file)
    finally:
        tmp.unlink(missing_ok=True)


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def latest(out, code, before=None):
    for path in sorted((out / "history" / code).glob("*.json"), reverse=True):
        if not before or path.name[:10] < before:
            return read_json(path)


def csv_safe(x):
    if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + x
    if isinstance(x, float):
        return round(x, 6)
    return x


def export(out, code):
    # Keep the last successful observation per collection day in the long CSV.
    files = {f.name[:10]: f for f in sorted((out/"history"/code).glob("*.json"))}
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow(["采集时间（北京时间）", "证券代码", "名称", "行情日", "分类", "指标", "数值", "单位", "观测期或时间", "来源"])
    for file in files.values():
        s = read_json(file)
        base = [s["asof"], symbol(code).upper(), s["name"], s["trade"]]
        rows = [["价格", "收盘价", s["info"]["price"], "元", s["trade"], "行情估值"]]
        if s["model"]:
            for label, case in zip(("保守", "基准", "乐观"), s["model"]["cases"]):
                rows.append(["情景估值", label, case["value"], "元", s["asof"][:10], "本地模型"])
        if s["relative"]:
            for p, v in zip((25, 50, 75), s["relative"]["levels"]):
                rows.append(["历史比较", f"历史倍数 P{p} 折算", v, "元", s["trade"], "本地模型"])
        for row in rows + s["factors"]:
            w.writerow([csv_safe(x) for x in base + row[:6]])
    atomic(out / "history" / code / "factors.csv", buf.getvalue(), "utf-8-sig")


def render(stocks, failed):
    template = (ROOT / "report.tpl").read_text(encoding="utf-8")
    script_data = encode({"stocks": stocks, "failed": failed}).replace("<", "\\u003c")
    return template.replace("__PAYLOAD__", script_data)


def collect(codes, settings, out, offline=False, lookup=False):
    now = datetime.now(CN)
    stocks, failed = [], {}
    if not offline:
        print("读取大盘、利率、市场情绪和政策信息…", flush=True)
        common = Feeds().fetch(shared_feeds())
    for code in codes:
        try:
            print(f"{code}  正在{'读取快照' if offline else '采集、核对和估值'}…", flush=True)
            if offline:
                result = latest(out, code)
                if not result:
                    raise ValueError("暂无本地快照")
            else:
                feeds = Feeds().fetch(stock_feeds(code))
                for key in ("行情估值", "财报"):
                    if key in feeds.errors:
                        raise ValueError(key + "不可用，" + feeds.errors[key])
                sector = feeds.industry(settings["benchmarks"])
                previous = latest(out, code, now.date().isoformat())
                result = compile_stock(code, feeds, common, sector, now, settings, previous)
                path = out / "history" / code / (now.strftime("%Y-%m-%d_%H%M%S_%f") + ".json")
                atomic(path, encode(result))
                try:
                    export(out, code)
                except (OSError, ValueError) as e:
                    result["errors"]["CSV 导出"] = "请关闭已打开的 CSV 再试。" + str(e)[:100]
            stocks.append(result)
            cases = result["model"]
            display = " / ".join(f"{r['value']:.2f}" for r in cases["cases"]) if cases else "暂不适用"
            print(f'  {result["name"]}  {result["trade"]} 收盘 {result["info"]["price"]:.2f} 元'
                  f'  情景估值 {display}  已取得 {sum(r[2] is not None for r in result["factors"])} 项数值')
            if result["errors"]:
                print("  缺失或异常项目 " + "、".join(result["errors"]))
        except (ValueError, KeyError, IndexError, TypeError, OSError, ArithmeticError) as e:
            failed[code] = str(e) or type(e).__name__
            print(f"  {code} 未更新，{failed[code]}")
    if not stocks:
        print("没有可用结果。已保留原报告及历史快照。")
        return None, 1
    file = out / ("lookup.html" if lookup else "report.html")
    atomic(file, render(stocks, failed))
    print(f"报告已保存至 {file}")
    return file, (2 if failed else 0)


def main():
    parser = argparse.ArgumentParser(description="更新沪深 A 股研究报告")
    parser.add_argument("codes", nargs="*", help="六位股票代码，留空使用 watchlist.txt")
    parser.add_argument("--pick", action="store_true", help="交互输入，不修改自选股")
    parser.add_argument("--open", action="store_true", help="完成后打开报告")
    parser.add_argument("--offline", action="store_true", help="离线重建上次报告")
    parser.add_argument("--out", type=Path, default=ROOT, help="输出目录")
    args = parser.parse_args()
    text = " ".join(args.codes)
    if args.pick:
        text = input("输入股票代码，多只用空格或逗号分隔。直接回车更新自选股 > ").strip()
    codes = codes_from(text or (ROOT / "watchlist.txt").read_text(encoding="utf-8-sig"))
    settings = read_json(ROOT / "settings.json")
    file, status = collect(codes, settings, args.out.resolve(), args.offline, bool(text))
    if file and args.open:
        webbrowser.open(file.as_uri())
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError) as e:
        print(f"更新失败，请检查配置文件或文件占用。{e}", file=sys.stderr)
        sys.exit(1)
