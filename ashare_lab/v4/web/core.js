const lowLabel='低换手 50', baseLabel='普通 50', ixLabel='沪深 300';
const money=x=>x==null?'—':Number(x).toLocaleString('zh-CN',{maximumFractionDigits:2,minimumFractionDigits:2});
const rateLabel=(x,d=1)=>x==null?'—':pct(x,d);
const pp=(v,d=2)=>v==null?'—':diff(v,d)+' 点';
const delta=v=>`<b class="${v>0?'better':v<0?'worse':''}">${pp(v)}</b>`;
const qualify=r=>r.both?tag('同时改善','green'):r.win?tag('仅收益更高','blue'):r.safe?tag('仅回撤更小','blue'):tag('均未改善','warn');
const pairColors=[[lowLabel,C.green],[baseLabel,C.blue],[ixLabel,C.grey]];
const lengths=[[63,'63 日'],[126,'126 日'],[242,'242 日']];
const ui={mode:'net',span:0,kind:'half',trend:'全部',vol:'全部',joint:'全部',length:63,which:'demo',view:'positions',req:0};
const periodName=r=>r.fold||r.key||r.start;
function line(name,c,y,format,fill=false){return {name,c,y,format,fill}}
function drawPath(id,rows,mode='net',height=265){
 const raw=rows.map(r=>[r.low,r.base,r.ix]);
 const series=[0,1,2].map(k=>{
    if(mode==='count')return rows.map(r=>k?r.bn:r.ln);
    if(mode==='fee')return rows.map(r=>((k?r.bc:r.lc)-(k?rows[0].bc:rows[0].lc))/10000);
    let peak=raw[0][k];return raw.map(v=>{peak=Math.max(peak,v[k]);return mode==='dd'?v[k]/peak-1:v[k]/raw[0][k]})
 });
 const fmt4=mode==='dd'?v=>pct(v):mode==='count'?v=>int(v)+' 只':mode==='fee'?v=>fmt(v)+' 万':v=>fmt(v,4);
 const axis=mode==='dd'?v=>pct(v,0):mode==='count'?v=>int(v):mode==='fee'?v=>int(v)+'万':v=>fmt(v,2);
 const set=pairColors.slice(0,['count','fee'].includes(mode)?2:3);
 $(id+'Legend').innerHTML=legend(set);
 plot(id,rows.map(r=>r.d),[{base:mode==='net'?1:mode==='count'?50:0,label:axis,lines:set.map(([name,c],k)=>line(name,c,series[k],fmt4,k===0))}],height)
}
const resultHeads=['低换手收益','普通收益','收益差','低换手回撤','普通回撤','回撤改善','结论'];
const resultCells=r=>[pct(r.r),pct(r.c),delta(r.delta),pct(r.dd),pct(r.cd),delta(r.relief),qualify(r)];
function periodTable(rows,id,first){
 return table([first,'区间起止',...resultHeads],rows.map((r,i)=>tr([`<button class="link" data-idx="${i}">${periodName(r)} ↗</button>${r.complete===false?'<small>未完结</small>':''}`,r.start+'<small>'+r.end+'</small>',...resultCells(r)],`data-idx="${i}" class="clickrow"`)).join(''),id)
}
function bindDetails(id,rows){
 $(id).onclick=e=>{let r=e.target.closest('[data-idx]');if(r)detail4(rows[+r.dataset.idx])}
}
function detail4(r){
 const s=daily.slice(r.a,r.b+1),model=r.fold?`<h3>模型时间线</h3>
 <div class="phase"><div>训练信号<b>${r.fitFirst} 至 ${r.fitLast}</b>标签到 ${r.fitThrough} · ${int(r.train)} 条</div><div>校准信号<b>${r.calFirst} 至 ${r.calLast}</b>标签到 ${r.calThrough} · ${int(r.cal)} 条</div><div>测试信号<b>${r.first} 至 ${r.last}</b>${int(r.test)} 条 · ${int(r.n)} 条可评价</div></div>
 <p>跑赢可评价股票中位数的分类准确率为 ${pct(r.acc)}，Brier 分数为 ${fmt(r.brier,4)}。训练与校准阶段末尾均剔除跨界标签。收益归入前一收盘日的信号，最后一个信号需等下一交易日收盘才能计入。</p>`:'';
 modal((r.fold||r.key||r.days+' 日窗口')+' · 区间复核',`<div class="pair"><span>${r.start} 至 ${r.end}　·　${r.days} 个收益日</span>${qualify(r)}</div>
 ${stats([['收益差',pp(r.delta)],['回撤改善',pp(r.relief)],['低换手收益',pct(r.r)],['低换手回撤',pct(r.dd)]])}
 <div class="pair"><h3>区间走势</h3>${pill('detailChart',[['net','净值'],['dd','回撤']],'net')}</div>
 <div id="small4Legend"></div><div id="small4" class="plot"></div>
 ${table(['对象','收益','最大回撤'],[tr([lowLabel,pct(r.r),pct(r.dd)]),tr([baseLabel,pct(r.c),pct(r.cd)]),tr([ixLabel,pct(r.ix),pct(r.xd)])].join(''))}
 <p>起点环境为${r.trend}、${r.vol}，沪深 300 过去 60 日收益 ${pct(r.prior)}，20 日年化波动 ${pct(r.rv)}。环境标签仅描述起点。持仓与现金从前期连续结转。</p>${model}
 <div class="pair">${btn('detailCsv','导出区间净值 ↓')}${live?btn('fromHere','从这天起新建回放','primary'):''}</div>`);
 const paint=m=>drawPath('small4',s,m,200);paint('net');onPill('detailChart',paint);
 $('detailCsv').onclick=()=>exportPath(s);
 if(live)$('fromHere').onclick=()=>{$('dialog').close();newAccount(r.start)}
}
function exportPath(rows){
 csv('第四版-区间净值-'+rows[0].d,[['日期','低换手净值','普通净值','沪深300净值','低换手持仓数','普通持仓数','低换手单边换手','普通单边换手','低换手累计费用元（自全期起点）','普通累计费用元（自全期起点）'],...rows.map(r=>[r.d,r.low/rows[0].low,r.base/rows[0].base,r.ix/rows[0].ix,r.ln,r.bn,r.lt,r.bt,r.lc,r.bc])])
}
function method4(){
 const u=D.universe,h=D.walk;
 modal('第四版研究说明',`<h3>检验对象</h3><p>普通 50 每 5 个交易日选前 50 只等权调仓。低换手组保留排名前 250 的原持仓，正常情况下每期最多主动换出 12 只，偏离单只目标金额 20% 以内不微调。缺失信号、停牌和退市另行处理。两组均关闭大盘择时、动态仓位、止损与财务叠加，以便只比较换手规则。</p>
 <h3>模型样本外与策略筛选</h3><p>使用每日 20 个个股因子的全市场分位训练 LightGBM，以未来 5 个交易日复权收益能否超过可评价股票的中位数为目标。按原始分值排序，概率单独校准。每半年重新训练，使用此前 24 个月训练、12 个月校准，剔除跨界的 5 日标签。${h.days} 个信号日共 ${int(h.n)} 条预测，${int(h.known)} 条已到期且可评价。</p>
 <p>2014 年初至 2018-09-13 的历史为本次新增，2023 年以来的数据已用于第三版筛选。策略是事后提出的，新增历史也不能代替真实的前瞻观察。第四版调整了滚动训练频率，普通组沿用第二版的持仓规则。与第三版原报告不可直接相减。</p>
 <h3>如何判断稳定</h3><p>以每段起始净值为 1，最大回撤为本段内净值相对此前峰值的最低跌幅。收益差与回撤改善均为低换手组减普通组，单位为百分点。两项严格为正才算同时改善。完整半年、63 日窗口的三个趋势组和两个波动组均须超过半数，且各组至少有 5 个窗口。重叠窗口不能按独立实验解读。</p>
 <h3>交易与估值</h3><p>首日收盘建计划，下一交易日开盘先卖后买。初始 100 万元，买入 8、卖出 13 个基点，含佣金及滑点，年化按 242 个交易日。开盘涨停不买、跌停不卖，受阻卖单逐日重试至重新调仓，停牌沿用最近估值，确认退市且缺价时核销。整手买入，分红与转送采用复权等价份额。单边换手为买卖额之和除以开盘总资产的两倍，按计划调仓次数平均。</p>
 <p>50 是目标数量。低换手组有 ${int(D.checks.above)} 个交易日超过目标，最高 ${D.checks.maxN} 只。市场环境页附有严格的 50 只上限对照。未还原逐日风险警示名单、历史实际税费、排队、冲击成本和容量，指数为价格指数。真实交易可有明显偏差。</p>
 <h3>行情覆盖</h3><p>腾讯日线与本地 MoneyTree 清单覆盖 ${u.fromDay} 至 ${u.end}，${int(u.symbols)} 个证券代码含 ${u.retired} 只退市，${int(u.rawBars)} 条日线。缺价代码 ${u.noBars.join('、')}。${u.uncertain} 个公司行动日存在未解析事件。行业与名称为快照，仅供展示。样本历史可能存在漏报和幸存者偏差。</p>
 <p>方案记录于 ${D.plan.locked.replace('T',' ')}，达标条件记录于 ${D.criteria.locked.replace('T',' ')}。${live?'模拟账本仅保存在本机。':'这是离线快照，双击启动研究台V4.cmd 可使用本机模拟账本。'}</p>`)
}
function display4(){
 const routes={overview:overview4,walk:walk4,regimes:regimes4,paper:paper4};
 const id=location.hash.slice(1),active=Object.hasOwn(routes,id)?id:'overview';
 $('dialog').close();untip();plots.clear();
 all('nav a').forEach(a=>{const on=a.hash==='#'+active;a.classList.toggle('on',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
 all('main section').forEach(s=>s.hidden=s.id!==active);
 routes[active]();document.title=document.querySelector('nav a.on').textContent+' · A 股研究台 V4';window.scrollTo(0,0)
}
function initV4(){
 all('[data-icon]').forEach(i=>i.innerHTML=svg(icons[i.dataset.icon]));
 $('service').textContent=live?'本地研究服务':'离线快照';$('snapshot').textContent=last.d;
 $('close').onclick=()=>$('dialog').close();$('dialog').onclose=()=>{plots.delete('small4');untip()};
 $('help').onclick=$('guide').onclick=method4;
 let pending;window.addEventListener('resize',()=>{clearTimeout(pending);pending=setTimeout(()=>{for(const f of plots.values())f()},120)});
 window.addEventListener('hashchange',display4);display4()
}
