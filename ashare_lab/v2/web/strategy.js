let sim=D.presets['20'],simMode='return',logMode='trades',simRun=0;
const sorts=[['beat','跑赢中位数概率'],['up','个股上涨概率'],['momentum','近 5 日涨幅']];
const fields=['size','order','step','start','end','gate','fee','slip','sell'];
const presets=[10,20,50,100];
const isPreset=c=>fields.every(k=>c[k]===D.presets[c.size].config[k]);
function backtestView(){
 const c=sim.config;
 const cost=(key,label)=>`<label>${label}（基点）<input type="number" min="0" max="100" step="0.1" required id="bt_${key}" value="${c[key]}"></label>`;
 $('backtest').innerHTML=head('策略回测','用历史样本外预测生成持仓，次日开盘执行 · 初始资金 100 万元',btn('navExport','导出净值 ↓'))+
 `<article class="card"><div class="pair"><h2>模拟参数</h2><div class="tray" id="quick"><small style="align-self:center">默认组合</small>${presets.map(n=>btn('preset'+n,'前 '+n+' 只','btn'+(isPreset(c)&&c.size===n?' on':''))).join('')}</div></div>
 <form id="btForm" class="strategyControls spaced">
 ${control('bt_order','排序依据',sorts,c.order)}
 ${control('bt_size','目标持仓',presets.map(n=>[n,'前 '+n+' 只']),c.size)}
 ${control('bt_step','调仓间隔',[1,5,10,20].map(n=>[n,n+' 个交易日']),c.step)}
 ${control('bt_start','起始信号日',days,c.start)}
 ${control('bt_end','期末估值日',days,c.end)}
 ${control('bt_gate','大盘过滤',[[0,'关闭'],[1,'仅大盘概率 > 50%']],c.gate)}
 ${cost('fee','单边费率')+cost('slip','单边滑点')+cost('sell','卖出附加')}
 <button class="primary" type="submit" id="btGo">运行回测</button>
 </form>
 <p class="note" id="btMsg" role="status">${live?'1 基点为成交额的 0.01%。打开大盘过滤后，调仓信号日沪深 300 上涨概率不超过 50% 时目标仓位为零。':'离线版可切换四组默认结果。启动本地服务后可修改回测参数和导出完整成交流水。'}</p></article>
 <div id="btOutput" style="display:contents"></div>`;
 const token=++simRun;
 for(const n of presets)$('preset'+n).onclick=()=>{sim=D.presets[n];backtestView()};
 if(!live)all('input,button,select',$('btForm')).forEach(e=>e.disabled=true);
 $('btForm').oninput=()=>{$('btMsg').textContent='参数已更改。点击运行回测后，图表和明细将更新。'};
 $('btForm').onsubmit=async e=>{
   e.preventDefault();if(!live)return;
   const q=Object.fromEntries(fields.map(k=>[k,$('bt_'+k).value]));
   if(q.start>=q.end){$('btMsg').textContent='期末估值日需晚于起始信号日。';return}
   $('btMsg').textContent='正在逐日计算持仓、成交与净值…';$('btGo').disabled=true;
   try{
     const x=await api('backtest',q);if(token!==simRun)return;
     sim=x;backtestView();$('btMsg').textContent='计算完成。下方为本次参数的历史结果，费用和滑点均已扣除。';$('btOutput').firstElementChild.scrollIntoView({block:'nearest'})
   }catch{
     if(token===simRun){$('btMsg').textContent='计算失败，保留上次结果。请确认参数范围和本地服务状态。';$('btGo').disabled=false}
   }
 };
 renderSim()
}
function renderSim(){
 const {config:c,stats:s,counts,path:p,positions,years,recent}=sim;
 const cfg=`${sorts.find(o=>o[0]===c.order)[1]} · 前 ${c.size} 只 · 每 ${c.step} 日调仓${c.gate?' · 大盘过滤开启':''}`;
 const tradeSummary=Object.entries(counts).filter(x=>!['买入','卖出'].includes(x[0])).map(([k,n])=>esc(k)+' '+int(n)+' 次').join('，');
 const money=x=>fmt(x/10000,2)+' 万元';
 $('btOutput').innerHTML=`<div class="kpis">
 ${kpi('累计净收益',pct(s.total,2,true),'期末资产　'+money((1+s.total)*1e6),'main')}
 ${kpi('同期沪深 300',pct(s.bench,2,true),'价格指数 · 同期收盘比较')}
 ${kpi('累计收益差',diff(s.excess)+'<span>个百分点</span>','策略累计收益减去指数收益')}
 ${kpi('最大回撤',pct(s.dd),'按收盘净值计算')}
 </div>
 <div class="split"><article class="card">
  <div class="pair"><h2>策略表现</h2>${pill('simMode',[['return','收益走势'],['dd','回撤'],['exposure','仓位']],simMode)}</div>
  <p class="hint">${cfg}</p>
  <div id="btLegend"></div><div class="plot" id="btPlot"></div>
  <div class="note pair"><span>${c.start} 至 ${c.end}</span><span>共 ${int(s.days)} 个交易区间</span></div>
 </article><article id="benchCard" class="card">
   <div class="pair"><h2>风险与成本</h2>${tag('已扣成本','green')}</div>
   ${stats([['年化收益',pct(s.annual)],['年化波动率',pct(s.vol)],['夏普比率',fmt(s.sharpe,3)],['调仓期胜率',pct(s.win)],['平均盈亏比',fmt(s.payoff)],['均次单边换手',pct(s.turnover)],['累计模拟成本',money(s.fees)],['平均仓位',pct(s.exposure)]])}
   <p class="note">共 ${int(s.rounds)} 次计划调仓，买入 ${int(counts['买入']||0)} 笔，卖出 ${int(counts['卖出']||0)} 笔。累计成本含买卖费率、滑点与卖出附加。</p>
 </article></div>
 <div class="grid2">
  <article class="card"><h2>分年收益</h2>${table(['年份','策略收益','沪深 300','差值（百分点）'],years.map(([yr,a,b])=>tr([yr,signed(a),signed(b),diff(a-b)])).join(''))}<p class="note">首尾年度仅统计所选区间，跨年延续持仓。</p></article>
  <article class="card"><div class="pair"><h2>四组默认策略</h2>${tag('全期 · 固定参数')}</div>${table(['持仓','收益','最大回撤','夏普','换手'],presets.map(n=>{const z=D.presets[n].stats;return tr([n+' 只',signed(z.total),pct(z.dd),fmt(z.sharpe,3),pct(z.turnover,1)],isPreset(c)&&n===c.size?'class="focus"':'')}).join(''))}<p class="note">固定按跑赢概率，每 5 日调仓，关闭大盘过滤。买入成本 8 基点，卖出 13 基点。</p></article>
 </div>
 <article class="card">
 <div class="pair"><h2>参数敏感性 <small>固定前 20 只 · 全期</small></h2>${tag('独立于上方参数','blue')}</div>
 <p class="note">每次仅改变一项设置，对照默认组合。仅供历史比较，重复筛选同一段数据可能高估策略表现。</p>
 ${table(['模拟条件','累计净收益','年化收益','最大回撤','平均仓位','累计成本'],D.comparison.checks.map(a=>tr([esc(a.title),signed(a.total),signed(a.annual),pct(a.dd),pct(a.exposure),money(a.fees)])).join(''))}
 <div class="tint spaced">单边滑点从 5 个基点调到 10 个基点后，累计净收益从 <strong>${pct(D.comparison.checks[0].total,2,true)}</strong> 变为 <strong>${pct(D.comparison.checks[2].total,2,true)}</strong>。高换手使结果对每笔成本敏感。</div></article>
 <article class="card">
 <div class="pair">${pill('logMode',[['trades','最近执行记录'],['hold','期末持仓 · '+positions.length]],logMode)}
 ${live?`<a class="btn" href="/v2/trades.csv?${esc(new URLSearchParams(c).toString())}" download="交易明细.csv" id="tradeExport">导出完整流水 ↓</a>`:''}</div>
 <p class="note">${tradeSummary?'区间内发生'+tradeSummary+'。':'没有记录到受阻委托。'}未能卖出的仓位保留至后续可交易日。</p>
 <div id="tradeBody"></div></article>
 <article class="card"><details id="assumptions" open><summary>执行和统计假设</summary>
 <p>使用信号日收盘后的前 N 名，下一交易日按开盘价模拟调仓。先卖后买，买入按 100 股取整，科创板最低 200 股。持仓按复权口径连续估值，开盘价同时用于估算份额和成交金额。期末按收盘市值计价，未强制平仓。调仓周期不改变 5 日预测目标。</p>
 <p>开盘达到涨跌停代理价时分别阻止买入或卖出。停牌或缺价时不成交，卖出受阻逐日重试，买入受阻不顺延。缺价持仓沿用最近估值，确认退市且无报价时按零核销。主板、创业板及科创板、北交所分别采用 10%、20%、30% 的常规阈值，2026 年 7 月 6 日前主板恰好触及 ±5% 也按受阻处理。历史风险警示、例外交易日和竞价队列无法精确还原。</p>
 <p>费率为研究假设，非券商报价。未计最低佣金、冲击容量、分红税和现金利息。年化按 242 个交易日，夏普假定无风险利率为零，不满 20 日不报夏普和年化收益。胜率按两个调仓信号收盘间的正收益期数计算，含末段。盈亏比为盈利期和亏损期平均收益绝对值之比。换手按每次交易额除以开盘组合价值的两倍累计后除以计划调仓次数。</p>
 </details></article>`;
 function draw(){
   const a=simMode==='return';
   const lines=a?[{name:'策略净收益',c:C.green,y:p.map(v=>v[1]-1),fill:true},{name:'沪深 300',c:C.blue,y:p.map(v=>v[2]-1)}]:[{name:simMode==='dd'?'回撤':'实际仓位',c:simMode==='dd'?C.red:C.green,y:p.map(v=>v[simMode==='dd'?3:4]),fill:true}];
   $('btLegend').innerHTML=legend(lines.map(s=>[s.name,s.c]));
   plot('btPlot',p.map(x=>x[0]),[{label:v=>pct(v,0),ticks:5,base:0,lines:lines.map(s=>({...s,format:v=>pct(v)}))}],232)
 }
 function logs(){
   $('tradeBody').innerHTML=logMode==='trades'?table(['信号日','执行日','证券','代码','方向','结果','开盘价','等效股数','金额或核销额','成本（元）'],recent.map(([d,e,i,side,state,px,value,fee,q])=>tr([d,e,esc(stock(i)[2]),stock(i)[1],side,state==='成交'?state:tag(state,'warn'),fmt(px),fmt(q),fmt(value),fmt(fee)])).join('')):
     table(['代码','名称','板块','市值（元）','期末比重'],positions.map(([i,w])=>tr([stock(i)[1],esc(stock(i)[2]),esc(stock(i)[4]),fmt(w*(1+s.total)*1e6),pct(w)])).join(''));
 }
 $('navExport').onclick=()=>csv('策略净值-'+c.start+'-'+c.end,[['日期','策略净值','沪深300净值','回撤','仓位','持仓数',...fields],...p.map(x=>[...x,...fields.map(k=>c[k])])]);
 onPill('simMode',v=>{simMode=v;draw()});onPill('logMode',v=>{logMode=v;logs()});draw();logs()
}
