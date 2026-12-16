"""A 股单只股票的滚动概率实验。仅使用本地 CSV，不连接券商或行情服务。"""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "cmb_2016_2025.csv"
FIELDS = ["adj_close", "volume", "market_close", "sector_close"]
LOCAL = ["r1", "r5", "r20", "volatility20", "log_volume_ratio"]
CONTEXT = ["market5", "market_volatility20", "sector_minus_market5", "stock_minus_sector20"]
PROBS = ["half", "history", "local_cal", "full_raw", "full_cal"]


def load_prices(path):
    df = pd.read_csv(path, encoding="utf-8-sig", dtype={"date": str})
    required = {"date", *FIELDS}
    if required - set(df.columns):
        raise ValueError(f"缺字段 {sorted(required - set(df.columns))}")
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="raise")
    df = df.set_index("date").sort_index()
    if df.empty or df.index.hasnans or not df.index.is_unique:
        raise ValueError("日期为空或重复。请只提供一只股票，每个有效交易日一行。")
    extra = [k for k in df.columns if k.startswith("x_")]
    df = df[FIELDS + extra].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(df.to_numpy()).all() or (df[FIELDS] <= 0).any().any():
        raise ValueError("检查缺失值、非正价格或成交量。外部因子须在当时已可获得。")
    return df


def make_dataset(prices, horizon=5):
    """t 日收盘后出预测。仅标签及其结束日期使用未来数据。"""
    if horizon < 1:
        raise ValueError("预测天数必须为正整数")
    c, v, m, s = (prices[k] for k in FIELDS)
    x = pd.DataFrame(index=prices.index)
    for n in (1, 5, 20):
        x[f"r{n}"] = c / c.shift(n) - 1
    x["volatility20"] = x.r1.rolling(20).std()
    x["log_volume_ratio"] = np.log(v / v.shift(1).rolling(20).mean())
    x["market5"] = m / m.shift(5) - 1
    x["market_volatility20"] = (m / m.shift() - 1).rolling(20).std()
    x["sector_minus_market5"] = (s / s.shift(5) - 1) - x.market5
    x["stock_minus_sector20"] = x.r20 - (s / s.shift(20) - 1)
    # 仅接收显式标记为 x_ 的额外数值因子，避免意外使用其他标签列。
    x = x.join(prices.filter(regex="^x_"))
    x = x.iloc[20:].copy()
    if x.empty or not np.isfinite(x.to_numpy()).all():
        raise ValueError("指标不可计算，请检查历史长度和数据质量")
    x["end_date"] = x.index.to_series().shift(-horizon)
    x["return_h"] = c.shift(-horizon) / c - 1
    # 末尾未知结果须保留为空，不能误作“没涨”。
    x["up"] = (x.return_h > 0).astype(float).where(x.return_h.notna())
    return x


def sigmoid(z):
    return np.exp(-np.logaddexp(0.0, -z))


def design(x):
    a = np.asarray(x, dtype=float).reshape(len(x), -1)
    return np.column_stack([np.ones(len(a)), a])


def fit_logit(x, y, penalty):
    """牛顿法最小化平均对数损失 + penalty * ||斜率||² / 2，截距不惩罚。"""
    a, b = design(x), np.asarray(y, dtype=float)
    if not (0 < b.mean() < 1):
        raise ValueError("训练或校准样本只有一种结果")
    reg = np.full(a.shape[1], penalty)
    reg[0] = 0
    w = np.zeros(a.shape[1])

    def objective(coef):
        z = a @ coef
        return (np.logaddexp(0, z) - b * z).mean() + 0.5 * (reg * coef) @ coef

    for _ in range(80):
        p = sigmoid(a @ w)
        grad = a.T @ (p - b) / len(b) + reg * w
        if np.max(np.abs(grad)) < 1e-9:
            return w
        hess = (a.T * (p * (1 - p))) @ a / len(b) + np.diag(reg)
        step = np.linalg.solve(hess, grad)
        scale, old = 1.0, objective(w)
        while objective(w - scale * step) > old + 1e-14:
            scale /= 2
            if scale < 1e-10:
                raise RuntimeError("优化失败，检查输入因子")
        w -= scale * step
    raise RuntimeError("模型未收敛")


def fit_predict(train, cal, test, features):
    # 用训练期均值及标准差，极端值截断到 ±5 个训练期标准差。
    center = train[features].mean()
    scale = train[features].std(ddof=0).replace(0, 1.0)

    def transform(frame):
        return ((frame[features] - center) / scale).clip(-5, 5)

    w = fit_logit(transform(train), train.up, penalty=0.05)
    a = fit_logit(design(transform(cal)) @ w, cal.up, penalty=0.01)
    # 校准只做单调缩放。校准期若呈反向关系，使用校准期常数概率。
    if a[1] < 0:
        rate = cal.up.mean()
        a = np.array([np.log(rate / (1 - rate)), 0.0])
    z = design(transform(test)) @ w
    return sigmoid(z), sigmoid(a[0] + a[1] * z), w, a


def split_year(frame, year):
    start = pd.Timestamp(year=year, month=1, day=1)
    cal_start = start - pd.DateOffset(years=2)
    # 标签到期日必须严格早于下段首日。最后一个已知标签也不会越界。
    past = frame.loc[frame.end_date < start]
    train = past.loc[past.end_date < cal_start]
    cal = past.loc[past.index >= cal_start]
    test = frame.loc[frame.index.year == year]
    if len(train) < 450 or len(cal) < 300 or test.empty:
        raise ValueError(f"{year} 年数据不足。请推迟测试起年或补足历史数据。")
    return train, cal, test, past


def walk_forward(frame, first_year):
    extra = [f for f in frame if f.startswith("x_")]
    features = LOCAL + CONTEXT + extra
    predictions, audit = [], []
    for year in range(first_year, frame.index.max().year + 1):
        train, cal, test, past = split_year(frame, year)
        out = test[["end_date", "return_h", "up"]].copy()
        out["half"] = 0.5
        out["history"] = past.up.mean()  # 该年开始前已知的全部历史标签
        out["local_cal"] = fit_predict(train, cal, test, LOCAL)[1]
        raw, calibrated, w, a = fit_predict(train, cal, test, features)
        out["full_raw"], out["full_cal"] = raw, calibrated
        predictions.append(out)
        audit.append(dict(year=year, n_train=len(train), train_end=train.end_date.max(),
                          n_cal=len(cal), cal_first=cal.index.min(), cal_end=cal.end_date.max(),
                          test_first=test.index.min(), n_history=len(past),
                          cal_intercept=a[0], cal_slope=a[1], intercept=w[0],
                          **dict(zip(features, w[1:]))))
    if not predictions:
        raise ValueError("测试起年晚于输入行情")
    return pd.concat(predictions), pd.DataFrame(audit)


def evaluate(known):
    scores, bins = [], []
    for period, group in [("all", known), *known.groupby(known.index.year)]:
        y = group.up.to_numpy()
        for model in PROBS:
            p = group[model].to_numpy()
            clipped = p.clip(1e-12, 1 - 1e-12)
            loss = -(y * np.log(clipped) + (1 - y) * np.log1p(-clipped))
            scores.append(dict(period=period, model=model, n=len(y), predicted=p.mean(),
                               observed=y.mean(), brier=np.mean((p - y)**2), log_loss=loss.mean()))
            cuts = [0, 0.4, 0.45, 0.5, 0.55, 0.6, 1.0]
            for i, (lo, hi) in enumerate(zip(cuts, cuts[1:])):
                keep = (p >= lo) & ((p < hi) if hi < 1 else (p <= hi))
                if not keep.any():
                    continue
                bins.append(dict(period=period, model=model, band=i, lo=lo, hi=hi,
                                 n=keep.sum(), up_count=int(y[keep].sum()),
                                 predicted=p[keep].mean(), observed=y[keep].mean()))
    return pd.DataFrame(scores), pd.DataFrame(bins)


def paired_interval(known, block=20, draws=4000):
    """固定预测上的配对循环区块重抽样。只反映这段测试路径下的误差差异。"""
    d = ((known.full_cal - known.up)**2 - (known.history - known.up)**2).to_numpy()
    n = len(d)
    if n < block * 5:
        return (np.nan, np.nan)
    rng = np.random.default_rng(2025)
    means = np.empty(draws)
    for i in range(0, draws, 100):
        starts = rng.integers(0, n, size=(min(100, draws - i), (n + block - 1) // block))
        idx = (starts[:, :, None] + np.arange(block)) % n
        means[i:i + len(starts)] = d[idx.reshape(len(starts), -1)[:, :n]].mean(axis=1)
    return np.quantile(means, [0.025, 0.975])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("csv", nargs="?", type=Path, default=SAMPLE)
    cli.add_argument("--horizon", type=int, default=5, help="未来交易日数，默认 5")
    cli.add_argument("--first-year", type=int, default=2021, help="首次样本外测试年份")
    cli.add_argument("--out", type=Path, help="结果目录，同名结果会更新")
    args = cli.parse_args()
    prices = load_prices(args.csv)
    frame = make_dataset(prices, args.horizon)
    forecasts, audit = walk_forward(frame, args.first_year)
    known = forecasts.dropna(subset=["up"])
    if known.empty:
        raise ValueError("没有可评估的测试标签")
    scores, bins = evaluate(known)
    block = max(20, args.horizon)
    low, high = paired_interval(known, block)
    out = args.out or args.csv.resolve().parent / f"{args.csv.stem}_h{args.horizon}_{args.first_year}"
    out.mkdir(exist_ok=True, parents=True)
    for name, data in [("predictions", forecasts.reset_index()), ("metrics", scores),
                       ("calibration", bins), ("folds", audit), ("factors", frame.reset_index())]:
        path = out / (name + ".csv")
        if path.resolve() == args.csv.resolve():
            raise ValueError("输出文件与输入文件重名")
        data.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.10g")
    overall = scores.loc[scores.period == "all"].set_index("model")
    delta = overall.loc["full_cal", "brier"] - overall.loc["history", "brier"]
    result = [
        f"输入 {args.csv.name}，截至 {prices.index[-1]:%Y-%m-%d}，预测未来 {args.horizon} 个有效交易日的复权收盘收益是否为正",
        f"测试信号日 {known.index[0]:%Y-%m-%d} 至 {known.index[-1]:%Y-%m-%d}，共 {len(known)} 个已到期样本",
        "half 固定 50% | history 历史上涨率 | local_cal 量价校准 | full_raw 全部因子原始 | full_cal 全部因子校准",
        "Brier 与对数损失越低越好",
        overall.drop(columns="period").to_string(float_format=lambda a: f"{a:.6f}"),
        f"全因子校准减历史基准的 Brier 差值 {delta:+.6f}",
        (f"配对循环区块重抽样 95% 参考区间 [{low:+.6f}, {high:+.6f}]，区块 {block} 日，固定预测，不重新训练"
         if np.isfinite(low) else "样本不足，未计算区块重抽样区间"),
        "按年测试的 Brier 分数",
        scores.loc[scores.period != "all"].pivot(index="period", columns="model", values="brier").to_string(),
        "全因子校准后的概率分组",
        bins.loc[(bins.period == "all") & (bins.model == "full_cal")].to_string(index=False),
        f"数据末日 {forecasts.index[-1]:%Y-%m-%d} 的模型估计 {forecasts.full_cal.iloc[-1]:.2%}，该日标签未知，未计入评估。",
        "收益窗口有重叠。仅为研究示例，不代表交易收益、当前行情或投资建议。",
    ]
    report = "\n".join(result)
    (out / "summary.txt").write_text(report + "\n", encoding="utf-8-sig")
    print(report)


if __name__ == "__main__":
    main()
