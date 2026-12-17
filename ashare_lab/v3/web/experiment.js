let labRun=0,stopFilter='all';
const cfgLabel=(config)=>`前 ${config.size} 只　·　每 ${config.step} 日　·　${config.start} 至 ${config.end}`;
function lab(){
 const token=++labRun,c=session.pair.current.config;
 const numBox=(k,title,min,max,step=1)=>`<label>${title}<input id="p_${k}" type="number" min="${min}" max="${max}" step="${step}" value="${c[k]}" required></label>`;
 const switch3=(k,title,active)=>`<label class="switch"><input id="switch_${k}" type="checkbox" ${active?'checked':''}>${title}</label>`;
 const b=c.retain>1||c.rotate<100||c.band>0;
 $('lab').innerHTML=head('持仓与止损','调整组合约束，每次按相同日期和交易成本重算第二版对照。',`<div class="row">${btn('restore3','恢复第三版默认')}<a class="btn" href="#overview">查看对照 ↗</a></div>`)+
 `<article class="card">
 <div class="pair"><h2>模拟参数</h2>${tag(esc(session.name),'green')}</div>
 <form id="params3">
 <div class="ctlGroup spaced">${control('p_size','目标持仓',sizes3.map(x=>[x,'前 '+x+' 只']),c.size)}${control('p_step','调仓间隔',[1,5,10,20].map(x=>[x,x+' 个交易日']),c.step)}
 ${control('p_start','起始信号日',days,c.start)}${control('p_end','最后估值日',days,c.end)}</div>
 <div class="blockSet spaced">
 <div class="block" data-block="buffer">${switch3('buffer','降低换手',b)}
 <p class="hint">原持仓在前 N × 保留倍数以内时优先留用。替换上限约束常规轮换，止损和无信号退出单独处理。</p>
 <div class="ctlGroup">${numBox('retain','保留倍数',1,20)}${numBox('rotate','最多替换 %',5,100)}${numBox('band','权重容差 %',0,50)}</div></div>
 <div class="block" data-block="risk">${switch3('risk','动态仓位',c.risk)}
 <p class="hint">按沪深 300 波动率控制总仓位。跌破 60 日均线再乘以弱市系数，个股按波动率倒数分配。</p>
 <div class="ctlGroup">${numBox('target_vol','年化波动目标 %',5,60)}${numBox('bear','弱市系数 %',0,100)}</div></div>
 <div class="block" data-block="stop">${switch3('stop','成本与移动止损',c.hard>0||c.trail>0)}
 <p class="hint">每日收盘检查，两条规则分别相对平均成本和持有期最高收盘价。设为 0 可单独关闭。次日尝试卖出。</p>
 <div class="ctlGroup">${numBox('hard','成本止损 %',0,50,.1)}${numBox('trail','移动止损 %',0,60,.1)}${numBox('cool','冷静期（交易日）',0,60)}</div></div>
 <div class="block" data-block="finance">${switch3('finance','财务因子',c.finance>0)}
 <p class="hint">按权重把财务综合分与原始排名分位合成。缺失财报的股票保留原名次。<a class="link" href="#finance">查看因子与排名 →</a></p>
 <div class="ctlGroup">${numBox('finance','财务权重 %',0,100)}<label>原排名权重<input id="remain" disabled value="${100-c.finance}%"></label></div></div>
 </div>
 <details class="spaced"><summary>成本假设　<span class="mini" id="feeSummary"></span></summary>
 <div class="ctlGroup spaced">${numBox('fee','单边费率（基点）',0,100,.1)}${numBox('slip','单边滑点（基点）',0,100,.1)}${numBox('sell','卖出附加（基点）',0,100,.1)}</div></details>
 <div class="actionline"><p class="note" id="runNote" role="status">${live?'1 基点为成交额的 0.01%。未修改的默认组合可在版本对照页快速切换。':'离线版可在版本对照页切换预置组合。自定义参数和完整流水需启动本地服务。'}</p>
 <button id="run3" type="submit" class="primary">运行两版回测</button></div>
 </form></article><div id="result3" class="vstack"></div>`;
 const on=k=>$('switch_'+k).checked;
 function sync(){
  all('[data-block]').forEach(el=>all('input[id^=p_]',el).forEach(x=>x.disabled=!live||!on(el.dataset.block)));
  $('remain').value=(on('finance')?100-Number($('p_finance').value):100)+'%';
  const f=Number($('p_fee').value)+Number($('p_slip').value);
  $('feeSummary').textContent='买入 '+fmt(f,1)+' 基点，卖出 '+fmt(f+Number($('p_sell').value),1)+' 基点'
 }
 sync();
 all('[data-block]').forEach(el=>{
  const sw=$('switch_'+el.dataset.block);
  sw.onchange=()=>{
    if(sw.checked){
      const inputs=all('input[id^=p_]',el);
      const def=data3.defaults;
      if(el.dataset.block==='finance'&&+$('p_finance').value===0)$('p_finance').value=def.finance;
      if(el.dataset.block==='buffer'&&+$('p_band').value===0&&+$('p_retain').value===1&&+$('p_rotate').value===100)inputs.forEach(x=>x.value=def[x.id.slice(2)]);
      if(el.dataset.block==='stop'&&+$('p_trail').value===0&&+$('p_hard').value===0)inputs.forEach(x=>x.value=def[x.id.slice(2)])
    }
    sync()
  }
 });
 $('restore3').onclick=()=>{useCase('full');lab()};
 if(!live)all('#params3 input,#params3 button,#params3 select').forEach(a=>a.disabled=true);
 $('params3').oninput=()=>{sync();$('runNote').textContent='参数已更改，下方仍显示上一次结果。请运行两版回测。'};
 $('params3').onsubmit=async e=>{
   e.preventDefault();if(!live)return;
   const q=Object.fromEntries(Object.keys(c).map(k=>[k,k==='risk'?Number(on(k)):$('p_'+k).value]));
   if(!on('buffer'))Object.assign(q,{retain:1,rotate:100,band:0});
   if(!on('stop'))Object.assign(q,{hard:0,trail:0});
   if(!on('finance'))q.finance=0;
   if(q.start>=q.end){$('runNote').textContent='期末估值日应晚于起始信号日。';return}
   $('run3').disabled=true;$('runNote').textContent='正在计算每日仓位、成交与退出事件…';
   try{
    const pair=await request3('run',q);if(token!==labRun||$('lab').hidden)return;
    session.pair=pair;session.name='自定义组合';session.preset='custom';stopFilter='all';
    lab();$('runNote').textContent='两版回测已完成，对照页与本页已同步。';
    $('result3').scrollIntoView({block:'start'})
   }catch{if(token===labRun){$('run3').disabled=false;$('runNote').textContent='未能计算，请检查输入和本机服务。已保留上次的结果。'}}
 };
 labResult()
}
function labResult(){
 const {current:r,base:b}=session.pair,p=r.config,s=r.stats,z=b.stats;
 const d=r.path.map(x=>x[0]),avgLoss=r.stops.filter(v=>typeof v[7]==='number').map(v=>v[7]);
 $('result3').innerHTML=`<div class="pair"><h2>本次结果 <small>${cfgLabel(p)}</small></h2><a class="link" href="#overview">查看净值对照 ↗</a></div>
 <div class="kpis">
 ${kpi('累计收益',pct(s.total,2,true),'第二版 '+pct(z.total,2,true),'main')}
 ${kpi('最大回撤',pct(s.dd),'第二版 '+pct(z.dd))}
 ${kpi('平均换手',pct(s.turnover),'第二版 '+pct(z.turnover))}
 ${kpi('止损已成交',int(s.exits)+'<span>笔</span>',int(s.stops)+' 次触发 · '+int(s.blocked)+' 笔次受阻')}
 </div>
 <div class="split caseSplit">
 <article class="card"><h2>目标与实际仓位</h2>${legend([['实际收盘仓位',C.green],['本次目标仓位',C.blue]])}<div class="plot" id="riskPlot"></div>
 <p class="note">目标在计划调仓时更新。整手限制、权重容差、现金余额、受阻订单和止损会使实际仓位偏离目标。</p></article>
 <article class="card"><div class="pair"><h2>止损执行</h2>${tag('按实际成交记录','green')}</div>
 ${stats([['成本止损触发',int(r.stops.filter(x=>x[3]==='成本止损').length)],['移动止损触发',int(r.stops.filter(x=>x[3]==='移动止损').length)],['平均退出回报',avgLoss.length?pct(avg(avgLoss)):'—'],['冷静期',p.cool+' 日']])}
 <div class="tint spaced">${avgLoss.length?`最差一笔净退出回报 <strong>${pct(Math.min(...avgLoss))}</strong>。`:''}退出回报相对该笔持仓的平均成本，含买卖费用。受阻卖单将继续等待可成交的开盘，成交亏损可能超过触发阈值。</div></article></div>
 <article class="card"><div class="pair">${pill('traceView',[['stop','止损事件'],['hold','期末持仓'],['log','最近执行']],session.view)}
 <div class="row">${btn('exportStops','导出止损 ↓')}${live?`<a id="allOrders" class="btn" href="/v3/trades.csv?${esc(new URLSearchParams(p).toString())}" download="完整流水.csv">完整流水 ↓</a>`:''}</div></div>
 <div id="traces"></div></article>`;
 plot('riskPlot',d,[{base:0,label:v=>pct(v,0),lines:[{name:'实际仓位',c:C.green,format:v=>pct(v),y:r.path.map(x=>x[4]),fill:true},{name:'目标仓位',c:C.blue,format:v=>pct(v),y:r.path.map(x=>x[6])}]}],208);
 $('exportStops').disabled=!r.stops.length;
 $('exportStops').onclick=()=>csv('止损事件-'+p.start+'-'+p.end,[['信号日','执行日','证券代码','名称快照','触发类型','触发日相对成本','触发日相对高点','受阻次数','退出净收益'],...r.stops.map(([d,e,s,...v])=>[d,e,firm(s)[1],firm(s)[2],...v])]);
 function records(){
  const box=$('traces');
  if(session.view==='hold'){
   box.innerHTML=table(['名称','代码','建仓日','当前综合名次','期末权重','相对成本','距持有高点','财务分'],r.positions.map(([i,w,c,h,d,k,q])=>tr([esc(firm(i)[2]),firm(i)[1],d,int(k),pct(w),signed(c),pct(h),q==null?'—':fmt(q*100,1)])).join(''));
  }else if(session.view==='log'){
   box.innerHTML=table(['信号日','执行日','名称','代码','方向','原因','处理结果','成交额或核销额','费用'],r.recent.map(([d,e,i,side,why,st,px,val,fee])=>tr([d,e,esc(firm(i)[2]),firm(i)[1],side,why,st,moneyUnit(val),moneyUnit(fee)])).join(''))
  }else{
   const list=r.stops.filter(x=>stopFilter==='all'||(stopFilter==='block'?x[6]>0:x[3]===stopFilter));
   box.innerHTML=`<div class="pair spaced">${select('stopFilter',[['all','全部事件'],['成本止损','成本止损'],['移动止损','移动止损'],['block','卖出曾受阻']],stopFilter,'止损筛选')}<span class="mini">${int(list.length)} 条记录 · 按触发日倒序</span></div>`+table(['触发日','执行日','证券','代码','触发原因','相对成本','距高点','受阻次数','净退出回报'],list.map(([d,e,i,k,c,h,f,o])=>tr([d,e||'待成交',esc(firm(i)[2]),firm(i)[1],tag(k,k==='移动止损'?'blue':''),signed(c),pct(h),f||'—',typeof o==='number'?signed(o):o||'—'])).join(''));
   $('stopFilter').onchange=e=>{stopFilter=e.target.value;records()}
  }
 }
 onPill('traceView',k=>{session.view=k;records()});records()
}
