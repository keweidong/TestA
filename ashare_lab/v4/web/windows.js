const trends=['全部','上行','震荡','下行'],vols=['全部','常态波动','高波动'];
function drill(label,length){
 const keys=label.split(' · ');
 ui.kind=String(length);ui.joint='全部';ui.trend=keys.find(x=>trends.includes(x))||'全部';ui.vol=keys.find(x=>vols.includes(x))||'全部';
 location.hash='walk'
}
function downloadWindows(rows){
 const head=['折次','起始收盘','结束收盘','天数','低换手收益','普通收益','收益差','低换手最大回撤','普通最大回撤','回撤改善','沪深300','起点趋势','起点波动','60日收益','20日年化波动','同时改善','训练首日','训练标签截止','校准首日','校准标签截止','测试首日','测试末日','测试预测数','可评价数','完整半年'];
 csv('第四版-样本外窗口-'+ui.kind,[head,...rows.map(r=>[r.fold,r.start,r.end,r.days,r.r,r.c,r.delta,r.dd,r.cd,r.relief,r.ix,r.trend,r.vol,r.prior,r.rv,r.both?'是':'否',r.fitFirst,r.fitThrough,r.calFirst,r.calThrough,r.first,r.last,r.test,r.n,r.complete])])
}
function walk4(){
 const half=ui.kind==='half',source=half?D.folds:D.windows[ui.kind];
 const rows=source.filter(r=>(ui.trend==='全部'||ui.trend===r.trend)&&(ui.vol==='全部'||ui.vol===r.vol)&&
   (ui.joint==='全部'||(ui.joint==='同时改善')===r.both));
 const done=rows.filter(r=>r.complete!==false),n=done.length;
 const count=k=>done.filter(r=>r[k]).length, rate=k=>n?pct(count(k)/n,1):'—';
 const title=half?'半年测试期':ui.kind+' 日窗口';
 $('walk').innerHTML=head('样本外滚动回测',`每半年冻结一版模型　·　训练 24 个月　→　校准 12 个月　→　测试 6 个月`,btn('walkCsv','导出当前窗口 ↓'))+
 `<article class="card">
 <div class="pair">${pill('types',[['half','逐半年'],...lengths],ui.kind)}
 <div class="row">${select('trend4',trends.map(x=>[x,x==='全部'?'全部趋势':x]),ui.trend,'起点趋势')}${select('risk4',vols.map(x=>[x,x==='全部'?'全部波动':x]),ui.vol,'起点波动')}${select('both4',['全部','同时改善','未同时改善'],ui.joint,'改善情况')}${btn('reset4','重置','link small')}</div></div>
 ${stats([['完整'+title,int(n)],['收益更高',rate('win')],['回撤更小',rate('safe')],['同时改善',rate('both')]])}
 <p class="hint">${half?'末期尚未结束，只列示、不计入比例。每个测试日的下一日收益仅归属一轮。':'每 21 个交易日取一个起点，窗口会重叠。'} 统计随筛选更新。点击色块或表格可查看区间净值${half?'、训练和校准日期':''}。</p>
 <div class="strip ${half?'halves':''}" id="tiles">${rows.map((r,i)=>`<button class="${r.both?'joint':r.win?'onlyReturn':r.safe?'onlyRisk':'neither'} ${r.complete===false?'partial':''}" data-i="${i}" aria-label="${periodName(r)} 查看区间">${half?r.fold.replace('20','').replace('H1',' 上').replace('H2',' 下'):''}</button>`).join('')}</div>
 <div class="pair">${legend([['同时改善','#12816e'],['仅收益更高','#667dc5'],['仅回撤更小','#9ec7d1'],['均未改善','#d09857']])}<small>${rows.length?rows[0].start+' 至 '+rows.at(-1).end:'无匹配区间'}</small></div>
 </article>
 <article class="card"><div class="pair"><h2>${title}明细 <small>共 ${rows.length} 段</small></h2>${tag('改善为正表示回撤收窄','green')}</div>
 <p class="hint">差值单位为百分点。起点市场状态依据当时已收盘的沪深 300 数据判定。${half?'样本外预测按信号日分组，收益截至下轮首个收盘。':''}</p>
 ${table([half?'测试期':'起点','起止日期','起点环境',...resultHeads],rows.map((r,i)=>tr([`<button data-idx="${i}" class="link">${half?r.fold:'窗口 '+(rows.length-i)} ↗</button>${r.complete===false?'<small>未完结</small>':''}`,r.start+'<small>'+r.end+'</small>',r.trend+'<small>'+r.vol+'</small>',...resultCells(r)],`data-idx="${i}" class="clickrow"`)).reverse().join(''),'walkTable')}
 </article>
 <article class="card"><div class="pair"><h2>样本外时间边界</h2>${tag('已检查 '+D.folds.length+' 轮','green')}</div>
 <p class="hint">只使用下一阶段开始前已到期的 5 日标签。训练和校准列显示首个信号日至最后标签到期日，测试列显示信号日期。以下为全部轮次，不随上方窗口筛选。</p>
 ${table(['轮次','训练数据','校准数据','测试信号','测试条数','可评价','跑赢分类准确率'],D.folds.map((r,i)=>tr([`<button class="link">${r.fold} ↗</button>`,r.fitFirst+' ～ '+r.fitThrough,r.calFirst+' ～ '+r.calThrough,r.first+' ～ '+r.last,int(r.test),int(r.n),pct(r.acc)],`data-idx="${i}" class="clickrow"`)).reverse().join(''),'foldList')}
 </article>`;
 $('walkCsv').disabled=!rows.length;$('walkCsv').onclick=()=>downloadWindows(rows);
 $('reset4').onclick=()=>{ui.trend=ui.vol=ui.joint='全部';walk4()};
 onPill('types',key=>{ui.kind=key;walk4()});
 for(const [id,k] of [['trend4','trend'],['risk4','vol'],['both4','joint']])$(id).onchange=()=>{ui[k]=$(id).value;walk4()};
 all('#tiles button').forEach((b,i)=>{const r=rows[i];b.onclick=()=>detail4(r);
 b.onpointermove=e=>tip(e,`<b>${r.start} 至 ${r.end}</b><div>${r.trend} · ${r.vol}</div>收益差 ${pp(r.delta)}<br>回撤改善 ${pp(r.relief)}`);b.onpointerleave=untip});
 bindDetails('walkTable',rows);bindDetails('foldList',D.folds)
}

function regimes4(){
 const rows=D.groups[ui.length],s=rows[0],h=D.checks,boot=h.resample;
 const tiles=rows.slice(6);
 const show=(title,r)=>tr([title,pct(r.annual),pct(r.baseAnnual),delta(r.annual-r.baseAnnual),pct(r.dd),pct(r.cd),delta(r.dd-r.cd)]);
 const stress=D.stress.slice(0,5);
 const times=stress.filter(x=>x.both).length;
 const interval=arr=>pp(arr[0])+' 至 '+pp(arr[2]);
 $('regimes').innerHTML=head('市场环境与压力测试','按窗口起点的沪深 300 走势分组，之后的涨跌不参与分类。',pill('envLen',lengths,ui.length))+
 `<div class="split envSplit">
 <article class="card"><div class="pair"><h2>收益与回撤同时改善的比例</h2>${tag(ui.length+' 日 · '+s.n+' 段','blue')}</div>
 <p class="hint">点击色块查看组成窗口。深绿色代表超过半数，虚线格表示少于 5 段。</p>
 <div class="matrix"><span></span><span>常态波动</span><span>高波动</span>
 ${tiles.map((r,i)=>`${i%2?'':'<strong>'+trends[1+i/2]+'</strong>'}<button data-drill="${r.key}" class="${r.n<5?'uncertain':r.both>.5?'dark':r.both<.3?'weak':'mid'}">
 <b>${pct(r.both,1)}</b><span>${ratio4(r)} 段${r.n<5?' · 样本少':''}</span></button>`).join('')}</div>
 </article>
 <article class="card readings"><h2>起点如何分类</h2>
 <h3>趋势 <small>过去 60 日收益</small></h3>
 <div class="scale"><span>下行<br>低于 −5%</span><span>震荡<br>−5% 至 +5%</span><span>上行<br>高于 +5%</span></div>
 <h3>波动 <small>过去 20 日收益的年化标准差</small></h3>
 <div class="scale volScale"><span>常态波动<br>低于 25%</span><span>高波动<br>至少 25%</span></div>
 <p class="note">每 21 个交易日取一次样本。每段单独计算回撤，窗口有重叠。63 日为预设检验，126 日和 242 日作为补充。</p>
 </article></div>
 <article class="card"><div class="pair"><h2>分组对照</h2>${btn('envCsv','导出分组 ↓','link small')}</div>
 <p class="hint">差值取每个窗口两组表现相减后的中位数，单位为百分点。趋势组和波动组各自覆盖全部样本。</p>
 ${table(['起点环境','样本数','收益更高','回撤更小','同时改善','收益差中位数','回撤改善中位数','最低收益差'],rows.slice(0,6).map(r=>tr([`<button class="link" data-drill="${r.key}">${r.key} ↗</button>`,r.n,pct(r.win,1),pct(r.safe,1),`<div class="tableRate">${percentBar(r.both,true)}<b>${pct(r.both,1)}</b></div>`,delta(r.delta),delta(r.relief),pp(r.worst)])).join(''))}
 </article>
 <article class="card">
 <div class="pair"><h2>全期费用与持仓约束</h2>${tag('独立于上方窗口设置')}</div>
 <p class="hint">每行都是从相同本金重新撮合。零成本和持仓上限为看到主结果后增加的检查，不计入稳定判定。</p>
 ${table(['情景','低换手年化','普通年化','年化差','低换手回撤','普通回撤','回撤改善'],[show('标准费用 · 目标 50',D.stress[0]),show('买卖各加 10 基点',D.stress[5]),show('零成本',h.free),show('严格上限 50 只',h.limited)].join(''))}
 <div class="tint">${h.free.annual<h.free.baseAnnual&&D.low.annual>D.base.annual?'去掉费用后，低换手组年化收益低于普通组。净收益优势对费用假设敏感。':''} 严格上限情景在受阻旧仓仍占名额时跳过新开仓，实际只数始终不超过 50。</div></article>
 <article class="card"><div class="pair"><h2>将实际持仓限制在 50 只以内</h2>${tag(h.limited.criteria.passed?'严格上限通过':'严格上限也未通过',h.limited.criteria.passed?'green':'warn')}</div>
 <p class="hint">两组同时限制名额，用同一调仓日历复核。下表按完整半年和 63 日环境窗口分别统计，独立于顶部窗口选择。</p>
 ${table(['分组','样本数','目标 50 同时改善','最多 50 同时改善','严格上限收益更高','严格上限回撤更小'],h.limited.criteria.rows.map((r,i)=>tr([r.key,r.n,ratio4(D.verdict.rows[i])+' · '+pct(D.verdict.rows[i].both,1),'<b>'+ratio4(r)+' · '+pct(r.both,1)+'</b>',pct(r.win,1),pct(r.safe,1)])).join(''),'capTable')}
 </article>
 <article class="card">
 <div class="pair"><h2>首次调仓日敏感性</h2>${tag(times+' / 5 个起点同时改善',times>2?'green':'warn')}</div>
 <p class="hint">顺移 0 至 4 个交易日，从 100 万元空仓开始，持仓至同一截止日，覆盖 5 日调仓周期的全部相位。</p>
 ${table(['首次信号日','低换手年化','普通年化','年化差','低换手回撤','普通回撤','回撤改善'],stress.map(r=>show(r.start,r)).join(''))}
 <div class="insight"><b>收益差的不确定性</b>　按 ${boot.block} 日连续区块配对重采样 ${int(boot.n)} 次，年化收益差中间 95% 范围为 ${interval(boot.annual)}，回撤改善为 ${interval(boot.dd)}。${boot.annual[0]<0&&boot.dd[0]<0&&boot.annual[2]>0&&boot.dd[2]>0?'两项范围都跨零。':''}重采样只改变已实现的收益顺序与出现频率，无法消除策略筛选偏差。</div>
 </article>`;
 onPill('envLen',v=>{ui.length=+v;regimes4()});
 all('[data-drill]',$('regimes')).forEach(b=>b.onclick=()=>drill(b.dataset.drill,ui.length));
 $('envCsv').onclick=()=>csv('市场环境-'+ui.length+'日',[['环境','窗口数','收益更高比例','回撤更小比例','同时改善数','同时改善比例','收益差中位数','回撤改善中位数','最差收益差'],...rows.map(r=>[r.key,r.n,r.win,r.safe,r.wins,r.both,r.delta,r.relief,r.worst])])
}
