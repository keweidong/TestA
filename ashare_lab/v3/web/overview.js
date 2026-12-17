function overview(){
 const el=$('overview'),{base:b,current:a}=session.pair,p=a.config,x=a.stats,y=b.stats;
 const dd=x.dd-y.dd,earn=x.total-y.total,turn=y.turnover-x.turnover;
 const sizeOptions=sizes3.map(n=>[n,'前 '+n+' 只']);
 const preset=session.preset==='full'?'full':session.preset==='custom'?'custom':session.preset;
 const currentTitle=session.name;
 const chose=preset==='custom'?[['custom','当前自定义组合']]:[];
 const choices=[...chose,['full','第三版完整规则'],['buffer','仅降低换手'],['dynamic','低换手 + 动态仓位'],['stopped','再加入止损'],['noStop','完整规则去止损'],['noRisk','完整规则去动态仓位'],['noBuffer','完整规则去低换手'],['onlyFin','仅加财务因子'],['onlyRisk','仅加动态仓位'],['onlyStop','仅加止损'],['base','复现第二版']];
 const sub=`<span class="periodText">${p.start} 至 ${p.end}</span><span class="contextText">每 ${p.step} 日调仓　·　目标 ${p.size} 只　·　初始资金 100 万元</span>`;
 const labTitle=preset==='full'?'第三版':currentTitle;
 el.innerHTML=head('版本对照',sub,`<div class="row">${select('vset',choices,preset,'第三版情景')}${select('nset',sizeOptions,p.size,'持仓数')}${btn('edit','调整参数','primary')}</div>`)+
 `<div class="kpis">
 ${kpi('平均单边换手',pct(x.turnover),'第二版 '+pct(y.turnover)+'　·　'+(turn>=0?'降低 ':'增加 ')+fmt(Math.abs(turn)*100,2)+' 点','main')}
 ${kpi('累计净收益',pct(x.total,2,true),'第二版 '+pct(y.total,2,true)+'　·　'+diff(earn)+' 点','',spark(a.path.slice(-50).map(v=>v[1])))}
 ${kpi('最大回撤',pct(x.dd),'第二版 '+pct(y.dd)+'　·　'+(dd>=0?'收窄 ':'扩大 ')+fmt(Math.abs(dd)*100)+' 点','',spark(a.path.slice(-50).map(v=>v[3]),C.blue))}
 ${kpi('累计交易成本',fmt(x.fees/10000)+'<span>万元</span>','第二版 '+feeText(y.fees)+'　·　'+(y.fees>=x.fees?'节省 ':'多支出 ')+feeText(Math.abs(y.fees-x.fees)))}
 </div>
 <div class="split caseSplit">
  <article class="card">
   <div class="pair chartHead"><h2>组合表现</h2>${pill('chartMode',[['net','收益'],['dd','回撤'],['expo','仓位'],['cost','成本']],session.chart)}</div>
   <div id="chartLegend"></div><div id="navPlot" class="plot"></div>
   <div class="pair note"><span>${int(x.days)} 个交易区间　·　${int(x.rounds)} 次计划调仓</span><button class="link" id="exportNav">导出净值 ↓</button></div>
  </article>
  <article class="card">
   <div class="pair"><h2>收益与风险</h2>${tag(earn>0&&dd>0?'收益提高 · 回撤收窄':dd>0?'回撤收窄':earn>0?'收益提高':'未同时改善',earn>0&&dd>0?'green':'warn')}</div>
   <div class="metricPair pairFirst"><span>同区间</span><span>第二版</span><span>当前组合</span></div>
   ${[['年化收益','annual',v=>pct(v)],['年化波动','vol',v=>pct(v)],['夏普比率','sharpe',v=>fmt(v,3)],['平均仓位','exposure',v=>pct(v)],['调仓期胜率','win',v=>pct(v)],['成交笔数','trades',int],['止损成交','exits',int]].map(([s,k,f])=>{
    const val=o=>k==='trades'?(o.counts['买入']||0)+(o.counts['卖出']||0):k==='exits'?o.stats.exits||0:o.stats[k];return pairs(s,f(val(b)),f(val(a)))
   }).join('')}
  </article>
 </div>
 <div class="banner ${earn<0?'warn':''}"><strong>${esc(currentTitle)} · 前 ${p.size} 只</strong>　${earn===0&&dd===0?'两版累计净收益和最大回撤一致。':`与同条件第二版相比，累计净收益${earn>=0?'提高':'降低'} ${fmt(Math.abs(earn)*100)} 个百分点，最大回撤${dd>=0?'收窄':'扩大'} ${fmt(Math.abs(dd)*100)} 个百分点。`}${preset==='full'&&p.size===20?'当前完整规则未同时改善两项指标。':''} <a href="#validation" class="link">查看不同调仓起点 →</a></div>
 <article class="card"><div class="pair"><h2>逐步加入策略规则</h2>${tag('前 '+p.size+' 只 · 全期默认参数')}</div>
 <p class="hint">点击任一行可将对应情景载入上方图表。前一行到后一行只加入一组规则。</p>
 ${table(['策略组合','累计净收益','较上一步','最大回撤','平均单边换手','平均仓位','交易成本','夏普'],groups3.map((k,i)=>{
 const s=getCase(k,p.size).stats;return tr([`<button class="link">${esc(data3.book[k].title)}</button>`,signed(s.total),i?tagDiff(s.total-getCase(groups3[i-1],p.size).stats.total)+' 点':'—',pct(s.dd),pct(s.turnover),pct(s.exposure),feeText(s.fees),fmt(s.sharpe,3)],`class="clickrow ${preset===k?'focus':''}" data-case="${k}"`)
 }).join(''),'steps')}
 <p class="note">表中“点”指百分点，费用为模拟值。降低换手时设置保留区间、替换上限和权重容差。完整规则再加入财务排名，未对历史参数取优。</p></article>
 <div class="grid2">
 <article class="card"><h2>年度收益 <small>当前组合</small></h2>${table(['年份','第二版','当前组合','差值（点）','沪深 300'],a.years.map(([y,r,m],i)=>tr([y,signed(b.years[i][1]),signed(r),tagDiff(r-b.years[i][1]),signed(m)])).join(''))}<p class="note">各年延续原持仓，首尾年度只统计所选区间。基准为价格指数。</p></article>
 <article class="card"><div class="pair"><h2>持仓数量对照</h2>${tag('全期 · 完整规则')}</div>
 ${table(['目标数','第二版收益','第三版收益','收益差（点）','回撤收窄（点）'],sizes3.map(n=>{const t=D.presets[n],o=t.base.stats,q=t.current.stats;return tr([n+' 只',signed(o.total),signed(q.total),tagDiff(q.total-o.total),tagDiff(q.dd-o.dd)])}).join(''))}
 <p class="note">各档位同样从 ${days[0]} 开始。更换首次调仓日可能改变结果。</p></article></div>`;
 $('vset').onchange=e=>{useCase(e.target.value,p.size);overview()};
 $('nset').onchange=e=>{useCase(preset==='custom'?'full':preset,+e.target.value);overview()};
 if(preset==='custom'){$('nset').disabled=true;$('nset').title='自定义组合请通过调整参数更改持仓数量'}
 $('edit').onclick=()=>go('lab');
 $('steps').onclick=e=>{const r=e.target.closest('[data-case]');if(!r)return;useCase(r.dataset.case,p.size);overview();window.scrollTo(0,0)};
 $('exportNav').onclick=()=>csv('版本对照-'+p.start+'-'+p.end,[['日期','第二版净值','当前净值','指数净值','第二版回撤','当前回撤','第二版仓位','当前仓位','第三版目标仓位','当前持仓数','当日单边换手','累计成本','止损触发数',...Object.keys(p)],...a.path.map((row,i)=>[row[0],b.path[i][1],row[1],row[2],b.path[i][3],row[3],b.path[i][4],row[4],row[6],row[5],row[7],row[8],row[9],...Object.values(p)])]);
 function curve(){
  const m=session.chart;
  const rr=z=>z.path.map(v=>m==='net'?v[1]-1:m==='dd'?v[3]:v[4]);
  const lines=[];
  const add=(name,c,y,fill=false)=>lines.push({name,c,y,fill,format:v=>m==='cost'?moneyUnit(v)+' 元':pct(v)});
  if(m==='net')add('沪深 300','#b38b51',a.path.map(v=>v[2]-1));
  if(m==='cost'){
    add('累计交易成本',C.green,a.path.map(v=>v[8]),true)
  }else{
    add('第二版',C.blue,rr(b));
    add(labTitle,C.green,rr(a),true);
    if(m==='expo')add('目标仓位','#b38b51',a.path.map(v=>v[6]))
  }
  $('chartLegend').innerHTML=legend(lines.map(s=>[esc(s.name),s.c]));
  plot('navPlot',a.path.map(v=>v[0]),[{base:0,ticks:5,label:v=>m==='cost'?fmt(v/1e4,1)+'万':pct(v,0),lines}],267);
 }
 onPill('chartMode',m=>{session.chart=m;curve()});curve()
}
