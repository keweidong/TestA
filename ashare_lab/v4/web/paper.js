let currentPaper=null;
async function paperApi(action,body){
 const conf=body?{method:'POST',headers:{'Content-Type':'application/json','X-Paper-Request':'v4'},body:JSON.stringify(body)}:{cache:'no-store'};
 const r=await fetch('/v4/'+action,conf);
 const obj=await r.json();if(!r.ok)throw Error(obj.error||'账户请求失败');
 return obj
}
async function paper4(){
 const token=++ui.req;
 $('paper').innerHTML='<article class="card">正在读取模拟账户…</article>';
 try{
  const a=live?await paperApi('paper?id='+encodeURIComponent(ui.which)):D.paper[ui.which];
  if(token===ui.req&&!$('paper').hidden)showAccount(a)
 }catch(e){
  if(token!==ui.req)return;
  $('paper').innerHTML=`<article class="card"><h2>无法读取本机账本</h2><p class="hint">${esc(e.message)}。请检查第四版服务。</p>${btn('retry','重新读取')}</article>`;
  $('retry').onclick=paper4
 }
}
function newAccount(date){
 const lastDay=currentPaper?.last||last.d;
 modal('新建模拟账户',`<form id="newForm"><p>起始日收盘后生成首份计划。选择历史日期可逐日回放，选择行情末日可从空仓开始前瞻观察。每个账户独立保存。</p>
 <div class="newFields"><label>名称<input required id="pName" maxlength="30" placeholder="例如　低换手跟踪 01"></label>
 <label>首个信号交易日<input id="pDate" type="date" required min="${days[0]}" max="${lastDay}" value="${date||lastDay}"></label>
 <label>初始资金（元）<input id="pMoney" type="number" min="100000" max="100000000" step="1" required value="1000000"></label></div>
 <p class="hint">支持 10 万至 1 亿元，仅使用本地行情。自建回放从空仓起步，结果可能与连续持仓窗口不同。</p>
 <div class="pair"><span id="createError" role="alert" class="worse"></span><button class="primary" id="createNow">创建账户</button></div></form>`);
 $('newForm').onsubmit=async e=>{
   e.preventDefault();$('createNow').disabled=true;
   try{
    const data=await paperApi('create',{name:$('pName').value.trim(),start:$('pDate').value,capital:+$('pMoney').value});
    $('dialog').close();ui.which=data.id;ui.view='plan';
    if(location.hash!=='#paper')location.hash='paper';else showAccount(data)
   }catch(err){$('createError').textContent=err.message;$('createNow').disabled=false}
 }
}
async function movePaper(step){
 const account=currentPaper;const token=++ui.req;
 all('#paper button,#paper select').forEach(b=>b.disabled=true);
 try{
  const next=await paperApi('advance',{id:account.id,rev:account.rev,step});
  if(token!==ui.req||$('paper').hidden)return;
  ui.view='positions';showAccount(next);toast('已记账至 '+next.data.asof)
 }catch(e){toast(e.message);await paper4()}
}
function showAccount(a){
 currentPaper=a;const x=a.data,p=x.path.at(-1),isFuture=a.mode==='forward',flat=x.path.length===1;
 if(flat)ui.view='plan';
 const diffDay=a.remaining,kind=isFuture?'前瞻观察':'历史回放';
 const due=x.until===0;
 const message=due?`收盘计划已生成，待下一交易日开盘模拟。${x.plan.length} 条计划含保留和移出。`:`距下次调仓信号还有 ${x.until} 个交易日。${x.pending?'有 '+x.pending+' 笔待卖出，下一开盘重试。':'当前没有待卖单。'}`;
 $('paper').innerHTML=head('模拟持仓','低换手 50　·　仅在本机模拟，按已收盘行情推进，不连接券商。',`<div class="row">${select('paperMenu',a.menu.map(v=>[v.id,v.name]),a.id,'账户')}${live?btn('newPaper','新建账户','primary'):tag('离线示例')}</div>`)+
 `<article class="card accountPanel">
 <div class="pair"><div><div class="row">${tag(kind,isFuture?'green':'blue')}<h2>${x.asof} 收盘</h2></div>
 <p class="hint">${x.start} 起　·　本金 ${money(x.capital)} 元　·　已计 ${x.path.length-1} 日　·　${diffDay?'还可推进 '+diffDay+' 日':'已到最新收盘'}</p></div>
 <div class="row" id="paperActions">${live?btn('reload4','刷新'):''}${btn('nextDay','推进 1 日','primary')}${btn('fiveDays','推进 5 日')}${btn('toLast','到最新日')}</div></div>
 <div class="tint"><strong>${flat?'尚无成交。':''}</strong>${message} ${!live?'双击“启动研究台V4.cmd”可创建和推进账户。':diffDay?'推进后自动保存，回看其他起点可新建账户。':'新交易日收盘后运行“更新V4模拟行情.cmd”，再刷新本页。'}</div>
 </article>
 <div class="kpis">
 ${kpi('总资产 · 元',money(x.wealth),'现金 '+money(x.cash)+' 元','main')}
 ${kpi('累计净收益',pct(p[1]-1,2,true),'同期普通组 '+pct(a.control.at(-1)[1]-1,2,true))}
 ${kpi('实际持仓',x.positions.length+'<span>只</span>','仓位 '+pct(p[4],1)+'　·　待卖 '+x.pending+' 笔')}
 ${kpi('累计交易成本 · 元',money(x.fees),x.rounds+' 次计划调仓　·　'+x.orders.filter(v=>v[6]==='成交').length+' 笔成交')}
 </div>
 <article class="card"><div class="pair">
 ${pill('ledgerTabs',[['positions','持仓 '+x.positions.length],['plan','计划 '+x.plan.length],['orders','流水 '+x.orders.length],['nav','净值对照']],ui.view)}
 ${btn('paperCsv','导出当前表 ↓','link small')}</div>
 <div id="ledgerBody"></div></article>`;
 $('paperMenu').onchange=()=>{ui.which=$('paperMenu').value;ui.view='positions';paper4()};
 if(live){
   $('reload4').onclick=paper4;$('newPaper').onclick=()=>newAccount()
 }
 for(const [id,n] of [['nextDay',1],['fiveDays',5],['toLast',-1]]){
   $(id).disabled=!live||!diffDay||(n===5&&diffDay<5);
   $(id).onclick=()=>movePaper(n)
 }
 onPill('ledgerTabs',v=>{ui.view=v;ledgerBody(x)});ledgerBody(x)
}

function ledgerBody(x){
 const v=ui.view,area=$('ledgerBody'),stock=r=>`<b>${esc(r.name)}</b><small>${esc(r.code)}</small>`;
 const exp=(head,rows,label)=>{
  $('paperCsv').disabled=!rows.length;$('paperCsv').onclick=()=>csv(label+'-'+x.asof,[head,...rows])
 };
 const hint=s=>`<p class="note">${s}</p>`;
 plots.delete('equity4');
 if(v==='positions'){
   const rows=x.positions;
   area.innerHTML=hint(rows.length?'按市值从高到低排列。分红送转按复权等价股折算，浮动盈亏已含买入费用。':'当前为空仓，收盘计划可在“计划”中查看。')+
   table(['股票','折算股数','均价','收盘价','市值（元）','权重','浮盈亏（元）','浮动收益','入场日','当日排名','状态'],rows.map(r=>tr([stock(r),money(r.qty),fmt(r.basis,3),fmt(r.price),money(r.value),pct(r.weight),money(r.pnl),signed(r.ret),r.entry,int(r.rank),r.pending?tag('待卖','warn'):r.stale?tag('待核估值','warn'):tag('持有','green')])).join(''),'positions4');
   exp(['代码','名称快照','折算股数','含费均价','收盘价','市值','权重','浮动盈亏','收益','入场日','收盘排名','待卖','停牌或待核'],rows.map(r=>[r.code,r.name,r.qty,r.basis,r.price,r.value,r.weight,r.pnl,r.ret,r.entry,r.rank,r.pending,r.stale]),'模拟持仓')
 }else if(v==='plan'){
   const rows=x.plan;
   area.innerHTML=hint(rows.length?'以当前收盘估算目标，下一交易日按开盘价格和可交易状态决定成交。概率指未来 5 日收益超过可评价股票中位数的概率。':'当前没有调仓计划或待重试的卖单。')+
   table(['股票','计划','收盘排名','跑赢概率','现市值（元）','目标参考（元）'],rows.map(r=>tr([stock(r),tag(r.action,r.action==='移出'?'warn':r.action==='保留'?'':'green'),int(r.rank),pct(r.prob),money(r.value),money(r.target)])).join(''),'plan4');
   exp(['代码','名称快照','计划','排名','跑赢概率','现市值','参考目标金额'],rows.map(r=>[r.code,r.name,r.action,r.rank,r.prob,r.value,r.target]),'模拟计划')
 }else if(v==='orders'){
   const cols=['信号日','执行日','代码','名称快照','方向','原因','结果','开盘价','成交或核销金额','成本','折算股数','信号排名'];
   area.innerHTML=`<div class="pair ledgerFilter">${pill('orderFilter',[['all','全部'],['done','成交'],['block','未成交 / 核销']],'all')}<span class="row">${btn('orderPrev','‹','square')}<small id="orderPage"></small>${btn('orderNext','›','square')}</span></div><div id="orderRows"></div>`;
   let filtered=[],page=0;
   const render=()=>{
    $('orderPage').textContent=(page+1)+' / '+Math.max(1,Math.ceil(filtered.length/80))+' 页 · '+int(filtered.length)+' 条';
    $('orderPrev').disabled=page===0;$('orderNext').disabled=(page+1)*80>=filtered.length;
    $('orderRows').innerHTML=table(['执行日','股票','方向','原因','结果','开盘价','折算股数','成交或核销额','成本','信号日','信号排名'],filtered.slice(page*80,page*80+80).map(([d,e,code,name,side,why,state,price,value,fee,qty,rank])=>tr([e,stock({name,code}),side,why,tag(state,state==='成交'?'green':'warn'),fmt(price),money(qty),money(value),money(fee),d,int(rank)])).join(''),'orders4');
    exp(cols,filtered,'模拟流水')
   };
   const filter=k=>{page=0;filtered=x.orders.filter(r=>k==='all'||(k==='done')===(r[6]==='成交')).reverse();render()};
   $('orderPrev').onclick=()=>{page--;render()};$('orderNext').onclick=()=>{page++;render()};onPill('orderFilter',filter);filter('all')
 }else{
   const c=currentPaper.control,lastC=c.at(-1),lastX=x.path.at(-1);
   const dd=Math.min(...x.path.map(r=>r[3])),baseDD=Math.min(...c.map(r=>r[2]));
   const rows=x.path.map((r,i)=>[...r,...c[i].slice(1)]);
   const series=rows.map(r=>({d:r[0],low:r[1],base:r[8],ix:r[2],lc:r[7],bc:r[10],ln:r[5],bn:r[12]}));
   area.innerHTML=stats([['净收益差',pp(lastX[1]-lastC[1])],['最大回撤改善',pp(dd-baseDD)],['低换手最大回撤',pct(dd)],['普通组最大回撤',pct(baseDD)]])+
   `<div class="pair"><h3>同日同本金对照</h3>${pill('comparePaper',[['net','净值'],['dd','回撤'],['fee','成本'],['count','只数']],'net')}</div><div id="equity4Legend"></div><div class="plot" id="equity4"></div>`+
   table(['收盘日','总资产（元）','低换手净值','普通净值','沪深 300','低换手回撤','普通回撤','仓位','持仓数','单边换手','累计成本'],rows.slice(-60).reverse().map(r=>tr([r[0],money(r[1]*x.capital),fmt(r[1],4),fmt(r[8],4),fmt(r[2],4),pct(r[3]),pct(r[9]),pct(r[4]),r[5],pct(r[6]),money(r[7])])).join(''),'equityList')+hint('两组使用相同的历史收盘日与资金，同步推进。表中资产、仓位、只数、换手和成本为低换手组数据，显示最近 60 条，导出包含全部历史。');
   const draw=m=>drawPath('equity4',series,m,230);
   draw('net');onPill('comparePaper',draw);
   exp(['收盘日','低换手净值','沪深300净值','低换手回撤','低换手仓位','低换手只数','低换手单边换手','低换手累计费用','普通净值','普通回撤','普通累计费用','普通单边换手','普通只数'],rows,'模拟净值')
 }
}
