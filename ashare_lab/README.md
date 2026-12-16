# A 股因子研究台

本机研究快照截至 2026 年 12 月 16 日。已完成 2018 年 9 月 14 日以来的日线和多因子入库，按年重训并对 2023 至 2026 年做样本外预测。最后一个已到期信号日为 2026 年 12 月 9 日。

## 怎么打开

- 双击 [启动研究台.cmd](启动研究台.cmd) 可在本机浏览器查询。入口为 [本地研究台](http://127.0.0.1:8776/)。已有实例时复用，关闭自己启动的控制台或按 Ctrl+C 可停止。服务只监听本机回环地址。
- [index.html](index.html) 可直接离线打开。它内含汇总、市场筛选、证券列表、模型比较与因子说明。逐日明细和重新训练需要本地服务。
- [实验记录](reports/实验记录.md) 解释结果。[完整评分](data/reference/scores.csv) 含各年份和各交易市场的指标。参考试验和独立试验均保存在本机。

## 操作示例

1. **模型对照**　先对比单股和联合 5 因子。两者使用相同的信号字段、标签、年度分割与校准方法。再切换联合扩展逻辑回归和 LightGBM。左图比较月度准确率或 Brier 分数，右图比较分组预测与真实上涨比例，指针移到数据点可看样本量。北交所在 2023 年没有同时满足单股训练和校准长度的配对样本。
2. **个股查询**　可按代码、名称、交易所、行业或上市状态筛选。表中的准确率均基于全测试期内同一只股票的配对样本。点击单只股票可查最近 12 个信号日和最后一次预测时的因子值。末次日期可能由于停牌、退市或缺值而早于数据截止日。
3. **因子实验**　按模块或单项勾选，点击“开始重训”。保留全市场固定对照，以所选因子重训扩展逻辑回归和 LightGBM。训练期间可以切换页面。每次生成单独的 `data/trials/试验编号/`，上次结果在重开页面后仍可读。配置可导出为 JSON，实际训练参数以本次保存的 settings.json 为准。
4. **数据核验**　核对各市场股票数量、原始价格抽查、训练/校准边界以及数据缺口。界面使用“未涨”包含下跌和持平。上涨概率仅预测方向，没有给出未来平均涨幅。

## 数据、范围与来源

| 项目 | 本轮口径 |
|---|---|
| 证券清单 | [MoneyTree](https://money-tree.eyunzhu.com/) 的 [证券列表](https://money-tree.eyunzhu.com/stocks/stocks_list.csv)，取人民币计价、上市期间与研究日历相交的记录。快照简称和行业仅用于查询 |
| 日线 | 腾讯行情 [个股日线示例](https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param=sh600036,day,,2026-12-16,2000,) 与 [沪深 300 日历](https://web.ifzq.gtimg.cn/appstock/app/newfqkline/get?param=sh000300,day,,2026-12-16,2000,)，每个代码最近 2,000 条原始交易记录，日历以指数为准 |
| 研究范围 | 5,803 个代码。其中全部 5,582 只在市股票及 217 只已退市股票有可用日线。区间中有行情的股票合计 5,799 只，截止日当天有 5,576 只股票有日线 |
| 例外 | 600680.SH 行情止于 2018-04-27。832317.BJ、833874.BJ、833994.BJ 的历史最后一条行情均早于北交所开市日 2021-11-15。不纳入这四个代码的区间外或新三板记录 |
| 数据核验 | 另取 MoneyTree 的 33 个交易日，183,693 条收盘价匹配，差异大于 0.0051 元的记录为 0。对照仅覆盖部分日期和收盘价。[逐日统计](reports/price_checks.csv) |
| 复权 | 使用日线附带的派息、送股、转增记录。参考[深交所除权除息公式](https://www.szse.cn/www/investor/knowledge/t20181017_555756.html)，除权参考价取整到分，用前收盘价除以参考价更新累积复权因子。95 条无法可靠转换的记录打标，跨过这些事件的目标和相关历史信号留空 |
| 缺口 | 首尾记录间共 24,387 个无日线的证券交易日，可能来自停牌或资料缺漏。未额外补价。当前证券清单及历史行情来自第三方快照，不能保证覆盖每一次代码变更、历史修订或遗漏的公司事件 |
| 限制 | 收盘后产生预测，比较第 5 个市场交易日的复权终价，中间停牌不顺延。退市无终价样本不计损失，存在选择偏差。未模拟实盘成交限制、费用、滑点或仓位。无自动下单和外部上传 |

## 本地数据库

[行情与因子库](data/ashare.duckdb) 使用 DuckDB。每行由 `sid` 与 `tid` 唯一定位。跨版本合并时用 symbol 与 trade_date，内部顺序编号可能随更新而变化。

| 表或视图 | 内容 |
|---|---|
| securities、calendar | 证券主表、交易板块、上市时间、交易日、沪深 300 收盘点位 |
| bars、daily | 原始价格、成交量（手）、换手百分数、金额（万元）、后向累计复权收盘价、事件标记。daily 视图同时显示代码、名称与日期 |
| corporate_actions、quality_flags | 原始分红文本、解析结果、异常日线标志 |
| factor_catalog、factors | 模块、字段名、公式、是否属于固定 5 因子对照，以及 9,213,671 行因子值 |
| outcomes | 标签 up5 与实际收益 return5。因子模块无法直接读到这些未来标签 |
| research | 联合查询视图。用于检查历史结果，建模时只允许选择因子目录中的字段 |

[预测结果库](data/reference/results.duckdb) 单独保存 predictions、folds、active_factors。预测列为 prior（截至测试年前的个股历史上涨率，空历史回退市场）、single（单股）、pool（联合 5 因子）、extended（扩展逻辑）、tree（LightGBM）。fit-年份.json 保存联合模型标准化和校准参数，gbm-年份.txt 保存对应树模型。

在 DuckDB 中可查任意股票的每日因子及到期结果。

```sql
SELECT symbol, trade_date, r5, vol20, breadth, rank5, cash120, return5, up5
FROM research
WHERE symbol = '600036.SH'
ORDER BY trade_date DESC
LIMIT 30;
```

## 调整因子

- [价格趋势](factors/price.py) 4 项，[波动风险](factors/risk.py) 3 项，[成交与流动性](factors/activity.py) 4 项，[日内价格](factors/intraday.py) 3 项。
- [市场与情绪](factors/market.py) 5 项，[市场排名与板块](factors/relative.py) 4 项，[分红与公司事件](factors/corporate.py) 2 项。板块按交易所与上市板划分，行业快照不进入历史特征。
- 在页面取消勾选，即从扩展模型中删除字段。固定 5 因子对照不变。选择相同的全量有效样本，便于配对比较。
- 修改计算窗口或添加公式时改对应模块的 FIELDS 和 calculate。新增文件要在 [模块入口](factors/__init__.py) 的 MODULES 注册。矩阵的行是股票，列是交易日，输出形状必须一致。先检查未来行情扰动测试，再重建数据库。更改固定对照的定义后，不应直接与旧版本分数混用。
- 后续接入财报、估值、政策、新闻和融资融券时，保留数据发布时间和时区，按当时可用时间向后匹配。盘后才公布的结果不能回填到当天收盘预测。当前 25 项因子没有使用这些未验证的数据。
- 训练和校准严格分年。训练标准化只使用当折训练数据。单股有效训练至少 240 行，校准至少 80 行，且都要涵盖两类标签。逻辑回归与树均使用独立前一年做单调 Sigmoid 校准，若斜率为负，回退为校准期常数。详见 [训练脚本](train.py)、[评估脚本](evaluate.py)。

## 复现与维护

本机使用 Codex 自带 Python 3.12、NumPy 与 pandas，DuckDB、SciPy、LightGBM 安装在项目的 vendor 子目录。其他环境可使用独立 Python 3.12 环境和 [依赖列表](requirements.txt)。项目保留了行情压缩缓存，因此复现本次结果无需再次从网络下载。

```powershell
Set-Location -LiteralPath 'D:\Tools\testA\ashare_lab'
$py = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -B -m unittest -v test_lab
& $py -B server.py --open
```

如果只改变因子勾选，直接使用页面重训，或将导出的 JSON 放在本目录后执行下列命令。新结果写入独立试验目录。

```powershell
& $py -B train.py --config .\factors.json
```

下列维护操作用于修改因子公式后重新建立参考实验，会更新对应文件。先保留要对比的版本，避免训练期间同时运行刷新程序。按行执行，任一步出错先查看错误再继续。

```powershell
& $py -B ingest.py
& $py -B audit.py
& $py -B train.py
& $py -B evaluate.py
& $py -B -m unittest -v test_lab
```

[抓取程序](fetch.py) 从 raw/universe.csv 读取证券清单，按截止日创建独立压缩缓存。更新到新日期时先同步证券清单，向 fetch.py 传入 YYYY-MM-DD，再用 ingest.py --end 指定同一天。该来源单次返回最近 2,000 条，更新会形成移动窗口，原日线快照应保留。若跨年，先调整 train.py 中的 YEARS 和训练区间。当前交付是固定快照，未配置自动更新。
