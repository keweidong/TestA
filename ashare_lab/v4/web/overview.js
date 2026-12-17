const ratio4=r=>`${r.wins} / ${r.n}`;
function percentBar(x,small=false){
 return `<div class="meter ${small?'thin':''}"><i style="width:${(x||0)*100}%;background:${x>.5?'#198571':'#cf9352'}"></i></div>`
}
function overview4(){
 const a=D.low,b=D.base,g=D.verdict,half=g.rows[0],vol=g.rows.at(-1),e=D.eras[0];
 const dd=a.dd-b.dd;
 $('overview').innerHTML=head('50 只低换手策略验证',`${days[0]} 至 ${last.d}　·　${D.folds.length} 轮样本外预测　·　两组初始各 100 万元　·　每 5 日调仓`,
 `<div class="row">${btn('rule','检验规则')}<a class="primary" href="#paper">模拟持仓 ↗</a></div>`)+
 `<div class="kpis">
 ${kpi('低换手组年化净收益',pct(a.annual),'普通组 '+pct(b.annual)+'　·　'+pp(a.annual-b.annual),'main')}
 ${kpi('最大回撤',pct(a.dd),'普通组 '+pct(b.dd)+'　·　'+(dd>0?'收窄 ':'扩大 ')+fmt(100*Math.abs(dd))+' 点')}
 ${kpi('平均单边换手',pct(a.turn),'普通组 '+pct(b.turn)+'　·　少 '+fmt(100*(b.turn-a.turn))+' 点')}
 ${kpi('完整半年同时改善',pct(half.both,0),half.wins+' / '+half.n+' 期　·　末期未计入')}
 </div>
 <div class="split">
 <article class="card trajectory">
 <div class="pair"><h2>连续持仓表现</h2>${pill('mode4',[['net','净值'],['dd','回撤'],['count','只数'],['fee','成本']],ui.mode)}</div>
 <div id="curve4Legend"></div><div class="plot" id="curve4"></div>
 <div class="pair"><div class="row">${select('era4',D.eras.map((v,i)=>[i,v.key]),ui.span,'图表区间')}<small id="dates4"></small></div>${btn('export4','导出净值 ↓','link small')}</div>
 <div class="note" id="curveNote"></div>
 </article>
 <article class="card decision"><div class="pair"><h2>稳定性检验</h2>${tag(g.passed?'通过':'未通过',g.passed?'green':'warn')}</div>
 <p class="hint">收益更高且最大回撤更小，才算同时改善。以下每组均须超过 50%。</p>
 <div class="rates">${g.rows.map((r,i)=>`<button data-go="${i}" class="rateLine" title="查看${r.key}窗口"><span>${r.key}</span>${percentBar(r.both)}<small>${ratio4(r)}</small><b>${pct(r.both,1)}</b></button>`).join('')}</div>
 <div class="pair note"><span>环境分组采用 63 日窗口</span><a class="link" href="#regimes">按环境查看 ↗</a></div>
 <div class="insight">${g.passed?'各组均达到预设门槛。':`<b>${g.fail.length} 组未过半</b>。高波动起点仅 ${vol.wins} / ${vol.n} 个窗口同时改善。`} <br>窗口按 21 个交易日滚动，彼此有重叠。</div>
 </article></div>
 <article class="card">
 <div class="pair"><h2>不同历史阶段的表现</h2><a class="link small" href="#walk">查看逐期回测 ↗</a></div>
 <p class="hint">按收盘日切段，持仓和现金连续结转。每段单独计算回撤，点击阶段可查看走势。差值单位为百分点。</p>
 ${periodTable(D.eras,'eras4','区间')}
 <div class="tint">新增早期历史截至 2018-09-13，未用于第三版的策略筛选。2023 年起的数据已参与选型。所有区间均使用同一套滚动模型规则，真实前瞻表现仍待观察。</div>
 </article>
 <article class="card"><div class="pair"><h2>交易与风险明细</h2>${tag('同一排名 · 同一交易成本')}</div>
 ${table(['组合','年化收益','年化波动','最大回撤','最低点','平均仓位','平均只数','年单边换手','累计成本'],[a,b].map((v,i)=>tr([i?baseLabel:lowLabel,pct(v.annual),pct(v.vol),pct(v.dd),v.trough,pct(v.exposure),fmt(v.number),fmt(v.annualTurn)+' 倍',fmt(v.cost/10000)+' 万元'])).join(''))}
 <p class="note">两组均使用收盘排名，下一交易日开盘撮合。目标 50 只，停牌或跌停可能使旧仓暂时无法卖出。${D.checks.above} 天低换手组实际超过 50 只，最高 ${D.checks.maxN} 只。<a href="#regimes" class="link">查看严格上限对照 ↗</a></p>
 </article>`;
 $('rule').onclick=method4;
 all('.rateLine').forEach((el,i)=>el.onclick=()=>drill(i?g.rows[i].key:'全部',i?'63':'half'));
 onPill('mode4',m=>{ui.mode=m;mainCurve()});
 $('era4').onchange=()=>{ui.span=+$('era4').value;mainCurve()};
 bindDetails('eras4',D.eras);mainCurve()
}
function mainCurve(){
 const r=D.eras[ui.span],rows=daily.slice(r.a,r.b+1),m=ui.mode;
 drawPath('curve4',rows,m,273);
 $('dates4').textContent=r.start+' 至 '+r.end;
 $('curveNote').innerHTML=m==='net'?`累计净收益　低换手 <b>${pct(r.r,1)}</b>　普通 ${pct(r.c,1)}　沪深 300 ${pct(r.ix,1)}`:
 m==='dd'?`区间最大回撤　低换手 <b>${pct(r.dd)}</b>　普通 ${pct(r.cd)}　沪深 300 ${pct(r.xd)}`:
 m==='count'?'首日为空仓。受整手、停牌或卖出受阻影响，实际只数可能偏离 50。':'从所选区间起点累计。费率含滑点，买入 8 个基点、卖出 13 个基点。';
 $('export4').onclick=()=>exportPath(rows)
}
