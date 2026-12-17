# 第四版 · 50 只低换手策略

双击 [启动研究台V4.cmd](../启动研究台V4.cmd)，或者进入 [本机 8779](http://127.0.0.1:8779/)。[离线页面](../v4.html) 内置完整历史检验和两套初始模拟示例，个人账本只在本地服务中可操作。第三版仍可单独打开。

## 推荐查看顺序

1. 在[稳定性总览](http://127.0.0.1:8779/#overview)对照年化净收益、最大回撤和换手。点曲线下方的区间，比较新增早期历史和原筛选期。图表切换不改变顶部全期指标。
2. 在[滚动回测](http://127.0.0.1:8779/#walk)点击半年色块，查看模型训练、校准和预测日期。单击表格行能查该段净值、回撤及导出 CSV。半年测试的起始收盘日也是上一轮的结束估值日，日收益没有重复。最后一期单列。
3. 在[市场环境](http://127.0.0.1:8779/#regimes)选择 63、126 或 242 个交易日，点击趋势和波动交叉格会筛出对应窗口。下方另列费用、持仓上限、调仓起点及配对区块重采样检验。
4. 在[模拟持仓](http://127.0.0.1:8779/#paper)选择账户，查看持仓、收盘计划、成交或受阻流水及净值对照。可把每个表导出到本机。两组的初始本金、调仓相位和记账日期一致。

## 模拟操作

- “历史回放 · 示例”从 2025-12-11 收盘开始，初始停在 2026-12-02 收盘。按 1 日、5 日或推进到最新收盘，自动保存在本机。历史回放使用真实历史数据。
- “前瞻观察 · 低换手 50”从 2026-12-16 收盘开始。账户初始 100 万元，生成首批候选，持仓和成交均为空。下一份完整行情到达后，按上一收盘信号和当日开盘价撮合，再用收盘价计价。不得把预览表当作已成交记录。
- 新建账户可以选择已有交易日和 10 万至 1 亿元的整数本金。支持从某个回测弹窗直接建账。每个账户从空仓独立开始，和连续持仓窗口有不同的初始条件。账本只向前推进，另选起点可再建账户。
- 上海时间收盘后 16 时起，双击 [更新V4模拟行情.cmd](../更新V4模拟行情.cmd)。程序读取沪深 300 已收盘日历，如有新数据则下载证券行情、计算因子和滚动排序，随后回到页面点“刷新”和“推进”。网络失败保留已下载的缓存。没有新交易日就不产生收益。没有设置自动任务，也没有下单接口。
- 更新沿用本机冻结的证券代码与上市退市快照。以后新上市、退市或改代码的公司需要另做证券清单维护。每批新增行情只给模拟模块使用。历史报告固定截至 2026-12-16。尚未发生的市场日期无法提前验证。
- 账本为 [paper.sqlite3](../data/v4/paper.sqlite3)，含账户、普通组对照、版本及摘要。可在关闭服务后复制备份。推进前会核对账户版本、当时的持仓和流水，检测到历史变化则保留旧记录。交易成本含佣金及滑点，按开盘成交额比例计提，未计实际冲击和特殊税费。分红送转按复权等价份额折算，现金和成本会与券商真实账单不同。

## 数据及边界

[实验报告](../reports/第四版实验报告.md) 汇总结果、假设和局限。原始数据来自本机 MoneyTree 证券清单与腾讯日线缓存，清单包含历史退市代码。主试验仅比较换手规则，关闭财务、择时、止损及动态仓位。20 个个股因子按当天横截面转换为分位。分值与校准概率针对 5 个交易日后能否跑赢可评价股票收益中位数，不能当作个股上涨概率。

近似涨跌停约束按市场板块、交易日和除权参考价处理。创业板以 2020-08-24 切换普通涨跌幅比例，依据[深交所关于创业板新规的说明](https://www.szse.cn/aboutus/trends/conference/t20200821_580925.html)与[创业板交易制度问答](https://investor.szse.cn/knowledge/t20200729_580056.html)。其他板块的近似处理沿用[第二版说明](../v2/README.md)，参考[上交所交易规则](https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml)和[北交所交易规则问答](https://www.bse.cn/qt/200025234.html)。风险警示名单、上市初期特殊规则、复牌、退市和公司行动的完整历史版本仍有缺失。规则用于研究模拟。

## 代码与复现

| 模块 | 作用 |
|---|---|
| [settings.py](settings.py) / [criteria.py](criteria.py) | 冻结试验参数和同时改善的门槛 |
| [backfill.py](backfill.py) / [prepare.py](prepare.py) | 补早期缓存、拼接无交叉日历、按年度构建因子与交易状态 |
| [walk.py](walk.py) | 半年滚动拟合，训练和校准期分别剔除未到期标签 |
| [market.py](market.py) / [第三版撮合](../v3/engine.py) | 共用选股、开盘成交、受阻重试与估值逻辑 |
| [analyze.py](analyze.py) / [diagnostics.py](diagnostics.py) | 连续净值、区间及分组、费用和持仓上限压力测试 |
| [paper.py](paper.py) / [refresh.py](refresh.py) | SQLite 模拟账本与增量日线。新增交易日只追加，不改写原样本外排名 |
| [publish.py](publish.py) / [页面入口](web/index.html) / [serve.py](serve.py) | 静态快照、本地交互页面与回环地址服务 |

已有缓存时用下列命令启动和核验。依赖沿用当前项目的 Python 3.12 与 vendor 目录。

```powershell
Set-Location -LiteralPath 'D:\Tools\testA\ashare_lab'
$py = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -B -m v4.serve --open
```

以下命令可另开 PowerShell，使用同一目录和 Python 路径。界面测试启动临时端口，使用临时数据库。

```powershell
& $py -B -m unittest test_lab v2.test_v2 v3.test_v3 v4.test_v4
$env:NODE_PATH = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
& $py -B -m v4.check_ui
```

仅改页面时运行 `python -B -m v4.publish`。使用已存模型信号重做检验可运行 `python -B -m v4.build`。如需重建历史，先关闭第四版服务释放内存映射文件，保留原始快照与账户备份，使用 `python -B -m v4.build --backfill --rebuild-history --workers 2`。该命令需要原有 raw/universe.csv 和 raw/2026-12-16 日线缓存。若已有早期缓存，无需再联网。所有命令中的 python 均可替换为上文的 `& $py`。参数和门槛记录在 [protocol.json](../data/v4/protocol.json) 与 [criteria.json](../data/v4/criteria.json)。新假设请另设实验输出目录以保留本轮证据。
