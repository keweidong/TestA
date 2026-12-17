# A 股研究台第二版

[打开本地应用](http://127.0.0.1:8777/)　·　[双击启动脚本](../启动研究台V2.cmd)　·　[单文件离线版](../v2.html)　·　[本轮实验报告](../reports/第二版实验报告.md)

## 四个研究视图

- [市场总览](http://127.0.0.1:8777/#market) 可切换信号日、图表区间和检验年份。上方卡片、大盘曲线与榜单随信号日更新。五组检验和模型成绩使用检验年份内已到期的记录，包含事后评价数据。
- [全市场排行](http://127.0.0.1:8777/#rank) 有 958 个交易日的独立快照。可以按交易所、板块、行业和证券名称筛选，按两类概率、涨幅或波动率排序。点击证券可查看截至当时的 60 期信号和个股因子原值。导出按钮保存全部筛选结果。历史简称和行业按本次清单显示，不进入训练或选股。
- [因子分析](http://127.0.0.1:8777/#factor) 可切换股票和大盘因子。点击一行查看滚动 Rank IC、五组收益、不同年度、剔除后误差。下方热力图按同一因子集合计算，两轴序号对应。点击任一格可以看到两项因子的名称与实际相关系数。
- [策略回测](http://127.0.0.1:8777/#backtest) 支持三种排序、四档目标持仓、四档调仓频率、任选起止交易日、调整费用和滑点、使用或关闭大盘过滤。点击“运行回测”重算资金、订单和持仓。下载净值及完整流水可在本机复查。四个默认组合与敏感性对照固定在全期，单独保留，方便比较。
- 左下方的[第一版与因子实验](http://127.0.0.1:8777/v1#factors) 保留原有模型、数据核验和勾选重训。第一版的试验隔离保存，不能直接覆盖第二版的独立预测。第二版因子剔除使用同样本的独立重训。

本地服务只监听回环地址。无需访问外网，关闭启动窗口或按 Ctrl+C 停止。离线文件内嵌最新榜单、全部汇总、因子分析和四组回测。查询其他日期、60 期个股明细、运行自定义回测、导出完整订单和重训需要本地服务。没有自动抓取、自动下单或对外发布。

## 数据与模型

[第一版数据库说明](../README.md) 列出来源、复权和缺口。第二版读取 [行情与因子库](../data/ashare.duckdb) 及 [第一版参考库](../data/reference/results.duckdb)。输出均保存在 [第二版数据目录](../data/v2)。

| 文件 | 用途 |
|---|---|
| [forecasts.duckdb](../data/v2/forecasts.duckdb) | rankings 按交易日和名次存储个股概率、已实现结果。market 存储每日沪深 300 信息与 5 项市场因子。universe 用 sid 关联名称和代码 |
| [model_scores.csv](../data/v2/model_scores.csv) | 三个独立目标的样本外指标、训练边界及样本数 |
| [effect.csv](../data/v2/effect.csv) 与 [daily_rank_ic.csv](../data/v2/daily_rank_ic.csv) | 全期、分年因子检验和逐日个股因子秩相关 |
| [ablation.csv](../data/v2/ablation.csv) | 逐因子完整和剔除模型的误差、方向正确率及差值 |
| [strategies.csv](../data/v2/strategies.csv) 与 [sensitivity.csv](../data/v2/sensitivity.csv) | 默认组合、各情景的参数与结果 |
| [comparison.json](../data/v2/comparison.json) | 版本对照、抽样区间和数据核验 |
| 各年度 fit、beat、up 文件 | 训练参数、校准参数、因子顺序和两类树模型 |
| tape 目录 | 回测所需的开盘价、估值、交易状态、每日排序与指数。回测引擎无须读取未来收益标签 |

可在 DuckDB 中直接查询历史榜单。

```sql
SELECT m.trade_date, u.symbol, u.name, r.pos, r.pbeat, r.pup,
       m.prob AS p_index, r.return5, r.beat
FROM rankings r
JOIN universe u USING (sid)
JOIN market m USING (tid)
WHERE m.trade_date = DATE '2025-01-02'
ORDER BY r.pos
LIMIT 20;
```

跑赢标签 beat 仅在结局可得时计算。pbeat 是跑赢概率，pup 是个股自身上涨概率，prob 是大盘上涨概率。return5 表示第 5 个市场交易日的复权收益。最新五日和缺少终价的样本不填零。

## 本地复现

使用原项目的 Python 3.12、[依赖清单](../requirements.txt) 与 vendor。下列命令从项目根目录启动第二版。

```powershell
Set-Location -LiteralPath 'D:\Tools\testA\ashare_lab'
$py = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
& $py -B -m v2.serve --open
```

只有在改动模型、公式或更新行情后才需要重建。先保存需要保留的第二版快照并停止占用内存映射文件的第二版服务。原始公式由 [因子模块](../factors) 管理。调整公式后先依照第一版说明重建基础表和同期参考库。保持两版使用相同日期和证券编号。

```powershell
& $py -B -m v2.build --workers 2
& $py -B -m unittest -v test_lab v2.test_v2
```

[构建入口](build.py) 顺序运行以下阶段。单独调整前端时只需要最后一步。

| 命令后缀 | 模块 |
|---|---|
| v2.models | [模型训练](models.py)，从因子目录中按 market 模块区分大盘和个股因子 |
| v2.analysis | [因子诊断](analysis.py)，日度、滚动和年度统计 |
| v2.ablation --workers 2 | [剔除重训](ablation.py)，80 次个股强弱模型与 20 次市场模型。相同模型快照可从中断处续算 |
| v2.tape | [回测行情准备](tape.py)，生成独立的开盘、估值与可成交状态数组 |
| v2.engine | [现金与持仓模拟](engine.py)，生成四组默认结果 |
| v2.checks | [同样本比较](checks.py) 与费用、大盘过滤和排序敏感性试验 |
| v2.publish | [页面打包](publish.py)，把网页和当前结果合并到 v2.html |

例行验证可直接运行上述 unittest。还可使用 [浏览器测试](check-ui.cjs) 验证页面、筛选和导出。本机安装的 Chrome 和 Playwright 已通过以下检查，运行时需保持本地服务开启。

```powershell
$env:NODE_PATH = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
node v2\check-ui.cjs
```

## 交易边界

开盘涨跌停按交易板块常规比例近似。主板及科创板参考[上交所交易规则](https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml)与[科创板问答](https://edu.sse.com.cn/tib/qa/c/4761956.shtml)，深市参考[深交所交易规则](https://www.szse.cn/lawrules/rule/trade/current/t20260424_620190.html)与[主板投资手册](https://investor.szse.cn/institute/rules/t20230629_601434.html)，北交所参考[股票交易规则问答](https://www.bse.cn/qt/200025234.html)。

历史库没有逐日风险警示标记。参考[上交所规则修订说明](https://www.sse.com.cn/aboutus/mediacenter/hotandd/c/c_20260424_10816474.shtml)，以 2026 年 7 月 6 日为分界，之前的主板开盘恰好为四舍五入到分的上下 5% 限价也按受阻处理。这个代理规则可能误伤普通股票，且无法识别所有特殊情形。模拟未还原历史逐笔、交易队列、资金冲击、佣金下限及分红税。详见实验报告。
