const fi3=D.fi;
let finRequest=0,fyr='all',finPage=1,filter3={q:'',venue:'all',sort:'new',availability:'all'};
function inspectFin(r){
 const [s,old,pos,b,q,period,notice,effective,modified,entered,...v]=r;
 const [,symbol,name,ex,board,ind]=firm(s);
 modal(name+'　'+symbol,`<div class="badgeRow">${tag(esc(board)+' · '+esc(ind))}${tag('信号日 '+session.fDate,'green')}</div>
 ${stats([['原始排名',int(old)],['综合排名',int(pos)],['跑赢概率',pct(b)],['财务综合分',q==null?'—':fmt(100*q,2)]])}
 <div class="tint">${q==null?'财报缺失、过期或有效项少于三项。保留第二版名次。':'财务权重 '+session.fWeight+'%，排名变化为'+posText(old-pos)+'。分值来自当日横截面的相对位置。'}</div>
 <h3>财务信息时间线</h3>
 <div class="inlineData">${[['报告期末',period],['公告日期',notice],['入库日期',entered],['更新日期',modified],['首次允许使用',effective],['当前信号日',session.fDate]].map(([k,d])=>`<div><small>${k}</small>${d||'—'}</div>`).join('')}</div>
 <p>公告、入库与更新日期中最晚一天之后的首个交易日才纳入。较旧财报的后续修订不会覆盖当时已有的新报告期。</p>
 ${table(['财务指标','数值','计算口径'],fi3.names.map((n,i)=>tr([n,pct(v[i]),esc(fi3.formulas[i])])).join(''))}
 <p>当期累计 ROE 和经营现金流指标按季度序号简单年化。负净资产不作为现金流比率分母。缺失指标按中性分 50 处理。</p>`)
}
async function finance(){
 const id=++finRequest,d=session.fDate;
 const f=fi3.coverage[days.indexOf(d)];
 $('finance').innerHTML=head('财务因子','按交易日可见财报重新排序 · 分值反映相对财务表现，不代表上涨概率。',dateBar('fin',d))+
 `<div class="kpis">
 ${kpi('财务覆盖率',pct(f[2]/f[1]),int(f[2])+' / '+int(f[1])+' 只股票','main')}
 ${kpi('报告年龄中位数',int(f[3])+'<span>天</span>','报告期末至所选信号日')}
 ${kpi('已匹配财报',int(fi3.matched)+'<span>条</span>',fi3.first.slice(0,7)+' 至 '+fi3.last.slice(0,7))}
 ${kpi('历史有效覆盖',pct(fi3.live/fi3.n),int(fi3.live)+' 条股票日记录')}
 </div>
 <article class="card"><div class="pair"><h2>综合排名 <small>${d}</small></h2>${btn('saveRanks','导出筛选结果 ↓')}</div>
 <div class="controls spaced">
 <label class="wide">名称或证券代码<input id="q3" placeholder="如 600036 或 招商银行" type="search" value="${esc(filter3.q)}"></label>
 ${control('v3','交易所',[['all','全部市场'],['SH','沪市'],['SZ','深市'],['BJ','北交所']],filter3.venue)}
 ${control('avail3','有效性',[['all','全部股票'],['yes','有效财报'],['no','保留原名次']],filter3.availability)}
 ${control('sort3','排序',[['new','综合名次'],['original','原始名次'],['best','财务分最高'],['rise','名次上升最多'],['fall','名次下降最多']],filter3.sort)}
 ${control('weight3','财务权重',live?[0,10,20,30,50,100].map(x=>[x,x+'%']):[[20,'20%']],session.fWeight)}
 </div><div id="tFin"><p class="note">正在读取报表和排名…</p></div>
 <p class="note">点击证券查看报告日期和原始指标。财务分至少需要 3 项有效值。排名基于跑赢概率分位和财务分的加权，缺报时保留原名次。此处调整权重只预览排名，回测权重请在<a href="#lab" class="link">持仓与止损</a>中设置。${live?'':'离线版只保存最新一期，历史财务数据请在本地服务中查询。'}</p></article>
 <div class="grid2">
 <article class="card"><div class="pair"><h2>因子与未来 5 日收益</h2>${select('finYear',yearOpts,fyr,'检验年份')}</div><div id="ic3"></div><p class="note">每日在有可用财报和到期收益的股票间算秩相关，再按日等权平均。首尾差为按因子值分组的前 20% 与后 20% 平均收益之差，不含成本。</p></article>
 <article class="card"><h2>财报时效与覆盖</h2>
 ${table(['年份','有效股票日','覆盖率','报告年龄¹'],fi3.byYear.map(([yr,v,n,age])=>tr([yr,int(v),pct(v/n),age+' 天'])).join(''))}
 <p class="note">¹ 每年取每日有效股票报告年龄中位数的中位数。排除期末距信号日超过 ${fi3.ageLimit} 天的报告。</p>
 <div class="banner warn spaced">历史修订造成滞后。财务源仅匹配到本次仍在市的 ${int(fi3.sourceSymbols)} 只股票。保留缺报股票的原名次可以避免直接排除它们，仍无法消除数据修订和样本选择偏差。</div>
 </article></div>`;
 dateEvents('fin',v=>{session.fDate=v;finPage=1;finance()});
 $('weight3').onchange=e=>{session.fWeight=+e.target.value;finPage=1;finance()};
 function ic(){
  $('ic3').innerHTML=table(['因子','Rank IC','正相关天数占比','首尾差（点）'],D.effect[fyr].map((r,i)=>tr([i===6?'财务综合分':fi3.names[i],withSign(r.ic,4),pct(r.rate),tagDiff(r.spread)],i===6?'class="focus"':'')).join(''))
 }
 ic();$('finYear').onchange=e=>{fyr=e.target.value;ic()};
 $('saveRanks').disabled=true;
 let v;
 try{v=d===last.d&&session.fWeight===20?D.ranks:await request3('finance',{date:d,weight:session.fWeight})}
 catch{if(id===finRequest)$('tFin').textContent='当前数据尚未载入，请检查本地服务。';return}
 if(id!==finRequest)return;
 function render(){
  const q=filter3.q.toLowerCase().replace(/\s/g,'');
  const sub=v.filter(r=>{const [,code,name,ex]=firm(r[0]);return (filter3.venue==='all'||filter3.venue===ex)&&(filter3.availability==='all'||(r[4]!=null)===(filter3.availability==='yes'))&&(!q||(code+name).toLowerCase().replace(/\s/g,'').includes(q))});
  if(filter3.sort!=='new')sub.sort((a,b)=>filter3.sort==='original'?a[1]-b[1]:filter3.sort==='best'?(b[4]??-1)-(a[4]??-1):(filter3.sort==='rise'?1:-1)*((b[1]-b[2])-(a[1]-a[2])));
  const size=15,n=Math.max(1,Math.ceil(sub.length/size));finPage=Math.min(n,Math.max(1,finPage));
  const visible=sub.slice((finPage-1)*size,finPage*size);
  $('tFin').innerHTML=table(['证券 / 代码','综合名次','原名次','排名变化','财务分','ROE 年化','营收同比','利润同比','报告期末','可用日期'],visible.map(([s,old,k,b,z,per,no,e,rev,ent,roe,revY,prof],i)=>
  tr([`<button>${esc(firm(s)[2])}<small>${firm(s)[1]}</small></button>`,`<b>${int(k)}</b>`,int(old),`<span class="${gain(old-k)}">${posText(old-k)}</span>`,z==null?'—':fmt(z*100,1),pct(roe),pct(revY),pct(prof),per||'—',e||'—'],`class="clickrow" data-fin="${i}"`)).join(''),'finTable')+
  `<div class="pg"><span>共 ${int(sub.length)} 只</span>${btn('fPrev','上一页')}<input type="number" id="jump3" min="1" max="${n}" aria-label="页码" value="${finPage}"> / ${n} 页 ${btn('fNext','下一页')}</div>`;
  $('finTable').onclick=e=>{const r=e.target.closest('[data-fin]');if(r)inspectFin(visible[+r.dataset.fin])};
  function page(i){finPage=i;render();$('finTable').scrollIntoView()}
  $('fPrev').disabled=finPage<=1;$('fNext').disabled=finPage>=n;
  $('fPrev').onclick=()=>page(finPage-1);$('fNext').onclick=()=>page(finPage+1);$('jump3').onchange=e=>page(parseInt(e.target.value)||1);
  $('saveRanks').disabled=!sub.length;
  $('saveRanks').onclick=()=>csv('财务排名-'+d,[['日期','财务权重%','代码','名称快照','原名次','综合名次','原跑赢概率','财务分位','报告期末','公告日','可用日','更新日','入库日',...fi3.names],...sub.map(([s,...a])=>[d,session.fWeight,...firm(s).slice(1,3),...a])]);
 }
 for(const [key,id] of [['q','q3'],['sort','sort3'],['availability','avail3'],['venue','v3']]){
   filter3[key]=$(id).value;
   $(id).oninput=e=>{filter3[key]=e.target.value;finPage=1;render()}
 }
 render()
}
