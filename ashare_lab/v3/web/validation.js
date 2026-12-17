let nPhase=20,phaseMode='both';
function validation(){
 nPhase=session.pair.current.config.size===50?50:20;
 const comp=data3, books=Object.values(comp.book);
 const tb=(items,id='')=>table(['对照情景','第二版收益','当前收益','收益差（点）','第二版回撤','当前回撤','回撤收窄（点）','平均换手'],items.map(r=>tr([
    id?`<button class="link">${esc(r.title)}</button>`:esc(r.title),signed(r.base.total),signed(r.current.total),tagDiff(r.diff.total),pct(r.base.dd),pct(r.current.dd),tagDiff(r.diff.dd),pct(r.current.turnover)
 ],id?`class="clickrow ${r.key==='full'?'focus':''}" data-case="${r.key}"`:'')).join(''),id);
 $('validation').innerHTML=head('稳健性检验','固定费用和交易规则，比较不同调仓起点、模块组合与市场区间。',btn('verifyCsv','导出全部对照 ↓'))+
 `<article class="card"><div class="pair"><h2>首次调仓日的影响</h2>${pill('phaseN',[[20,'前 20 只'],[50,'前 50 只']],nPhase)}</div>
 <p class="hint">每 5 个交易日调仓，从连续 5 个不同信号日启动，各自从 100 万元现金开始。统计同时提高收益与收窄最大回撤的起点数。</p>
 <div id="summaryPhase" class="compactGrid"></div>
 <div class="pair spaced"><h3>五个起点的逐项比较</h3>${pill('phaseView',[['both','同时改善'],['earn','累计收益'],['dd','最大回撤']],phaseMode)}</div>
 <div id="phaseRows"></div>
 <div class="tint spaced">所有组合的期末都是 ${last.d}。五段历史高度重叠，起点数量只能用来检查敏感性，不等于独立验证次数。表中回撤按负数展示，越接近零越好。</div></article>
 <article class="card"><div class="pair"><h2>模块对照</h2>${tag('固定前 20 只 · 每 5 日')}</div><p class="hint">点选策略名称，在版本对照页查看对应的逐日净值。所有行与第二版原策略比较。“再加入止损”相当于完整规则移除财务打分。</p>
 ${tb(books,'stressRows')}</article>
 <article class="card"><div class="pair"><h2>成本、频率与区间</h2>${tag('第三版完整规则','green')}</div>
 <p class="hint">两版同步修改对应的持仓数量、成本或周期。分段回测从空仓重启，调仓日也随之重排，因此分段回报不能直接相乘。</p>
 ${tb(comp.stress)}
 <p class="note">差值单位为百分点。换手率是交易金额除以开盘前持仓及现金总价值的两倍，累计后按计划调仓次数平均，包含中途止损。</p></article>
 <article class="card"><h2>差异的不确定性</h2>
 <div class="grid2 spaced">${[['累计收益差',comp.ci.total],['最大回撤收窄',comp.ci.drawdown]].map(([n,a])=>`<div class="tint"><h3>${n} · 95% 参考区间</h3><strong class="amt">${diff(a[0])} 至 ${diff(a[1])}</strong> 个百分点</div>`).join('')}</div>
 <p class="note">只针对全期前 20 只默认组合。两条净值曲线的日对数收益按相同连续 20 个交易日循环分块重抽 2,000 次，重新累计收益和回撤。未重新选股，未校正反复试验，两个区间都包含零。不能据此认定稳定优于第二版。</p></article>`;
 function render(){
   const sample=D.tests.filter(z=>z.size===nPhase);
   const phases=[0,1,2,3,4].map(k=>sample.filter(z=>z.phase===k));
   const both=z=>z.delta>0&&z.risk>0;
   $('summaryPhase').innerHTML=groups3.slice(1).map(k=>{
     const n=sample.filter(z=>z.case===k&&both(z)).length;
     return `<div class="detect"><small>${names3[k]}</small><strong>${n} <small>/ 5 个起点</small></strong><div class="rail"><i style="left:0;width:${n*20}%"></i></div></div>`
   }).join('');
   $('phaseRows').innerHTML=table(['起始信号日','第二版','仅降换手','再加动态','再加止损','完整规则'],
    phases.map(set=>tr([set[0].start,...set.map(r=>{
      if(phaseMode==='earn')return signed(r.total);
      if(phaseMode==='dd')return pct(r.dd);
      return r.case==='base'?'对照':both(r)?tag('同时改善','green'):r.delta>0?tag('仅收益提高','blue'):r.risk>0?tag('仅回撤收窄','blue'):tag('均未改善','warn')
    })])).join(''))
 }
 onPill('phaseN',k=>{nPhase=+k;render()});onPill('phaseView',k=>{phaseMode=k;render()});render();
 $('stressRows').onclick=e=>{const r=e.target.closest('[data-case]');if(r){useCase(r.dataset.case);go('overview')}};
 $('verifyCsv').onclick=()=>csv('策略对照与调仓起点',[['分组','初始信号日','策略','持仓数','第二版收益','方案收益','第二版回撤','方案回撤','第二版换手','方案换手','收益差','回撤收窄'],
   ...[...books,...comp.stress].map(r=>[r.group,r.changes.start||days[0],r.title,r.changes.size||20,r.base.total,r.current.total,r.base.dd,r.current.dd,r.base.turnover,r.current.turnover,r.diff.total,r.diff.dd]),
   ...D.tests.map(r=>{const b=D.tests.find(x=>x.size===r.size&&x.phase===r.phase&&x.case==='base');return ['调仓起点',r.start,r.name,r.size,b.total,r.total,b.dd,r.dd,b.turnover,r.turnover,r.delta,r.risk]})])
}
