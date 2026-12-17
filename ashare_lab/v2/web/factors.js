let domain='stock',fy='all',fk='range5',fs='rank',focusMode='ic';
function factorView(){
 $('factor').innerHTML=head('因子有效性分析','个股因子按日横向比较，大盘因子按时间比较。检验目标均为未来 5 日收益。',`<div class="row">${select('fyear',yearOpts,fy,'分析年份')}${btn('fExport','导出指标 ↓')}</div>`)+
 `<div class="pair">${pill('domain',[['stock','个股因子 · 20'],['market','大盘因子 · 5']],domain)}<span class="mini">已到期信号　${D.effect.first} 至 ${D.effect.last}</span></div>
 <div class="split">
 <article class="card"><div class="pair"><h2>因子检验</h2>${select('fSort',[['rank','按 |Rank IC|'],['delta','按剔除误差变化'],['recent','按近期相关性变化'],['gain','按模型权重']],fs,'因子顺序')}</div>
 <div id="fRecords"></div><div id="fNote" class="note"></div></article>
 <article class="card"><div id="fDetails"></div></article>
 </div>
 <article class="card"><div class="pair"><h2>因子相关性热力图</h2><div class="row mini">−1 <span class="heatKey"></span> +1</div></div>
 <p class="hint" id="heatHint"></p><div id="heatBody"></div><div id="heatInfo" class="tint spaced"></div></article>
 <article class="card"><details><summary>如何解读因子指标和删除实验</summary>
 <p>IC 是因子值与未来 5 日收益的皮尔逊相关系数，Rank IC 是两者的秩相关系数。正值表示高分组更强，负值表示低分组更强。个股指标按天等权，ICIR 为日 Rank IC 均值除以日标准差，未做年化。大盘只有一条时间序列，因此不展示日 ICIR。</p>
 <p>剔除实验每次移除一个因子，以相同年度切分、其他参数及相同样本重新训练。表格显示删除后的 Brier 分数减去原分数，乘 10,000 便于阅读。正数代表删除后概率误差增大。个股实验只检验跑赢中位数模型，大盘实验检验指数方向。</p>
 <p>模型权重为各年树模型分裂增益占比的平均值，或大盘逻辑回归标准化系数的绝对值。五组收益按原始因子从高到低分组，同值在分界处按比例分配。近期提示对比最近 60 个已到期信号日与此前 60 日，不受年度筛选影响。变号和相关性不代表显著性或因果关系。</p>
 </details></article>`;
 onPill('domain',v=>{domain=v;fk=v==='stock'?'range5':'marketvol';factorData()});
 $('fyear').onchange=e=>{fy=e.target.value;factorData()};
 $('fSort').onchange=e=>{fs=e.target.value;factorData()};
 factorData()
}
const normal=(x,k=4)=>x==null?'—':(x>0?'+':'')+fmt(x,k);
const scaled=x=>x==null?'—':normal(x*10000,3);
function factorData(){
 const isStock=domain==='stock',keys=isStock?D.stockFields:D.marketFields;
 const p=D.effect.periods[fy],m=p.metrics,drop=D.drop?.[fy],now=D.effect.recent,prev=D.effect.previous;
 const folds=D.folds.filter(f=>fy==='all'||String(f.year)===fy);
 function gain(k){const j=keys.indexOf(k);return avg(folds.map(f=>isStock?f.stockGain[j]:Math.abs(f.marketCoef[j])))}
 const value=k=>fs==='delta'?drop?.[k].delta||0:fs==='gain'?gain(k):fs==='recent'?Math.abs(now[k]-prev[k]):Math.abs(m[k].rank);
 const sorted=keys.slice().sort((a,b)=>value(b)-value(a));
 const importance=k=>isStock?pct(gain(k),1):fmt(gain(k),3);
 const tableHeaders=['因子','IC','Rank IC',...(isStock?['ICIR']:[]),'剔除 Δ × 10⁴',isStock?'增益':'系数绝对值'];
 const sign=x=>x==null?'—':x>0?`<span class="accent">${scaled(x)}</span>`:scaled(x);
 $('fRecords').innerHTML=table(tableHeaders,sorted.map(k=>{
  const v=m[k];
  return tr([`<button data-feature="${k}">${esc(meta[k].title)}</button>`,fmt(v.ic,3),`<b>${fmt(v.rank,3)}</b>`,...(isStock?[fmt(v.ir,2)]:[]),sign(drop?.[k].delta),importance(k)],`data-key="${k}" class="clickrow"`)
 }).join(''),'fList');
 $('fNote').innerHTML=`点击任一因子查看分组和历年明细。剔除 Δ 为删除该因子后 Brier 的增量，正值表示保留它有助于降低本次样本外误差。${drop?'':'删除实验尚在计算。'}`;
 function pick(k){
  fk=k;
  all('#fList tr[data-key]').forEach(x=>x.classList.toggle('focus',x.dataset.key===fk));
  const a=m[k],b=drop?.[k],change=now[k]*prev[k]<0,trend=change?'近期变号':Math.abs(now[k])<Math.abs(prev[k])*.5?'近期减弱':'方向未变';
  const years=D.folds.map(f=>[f.year,D.effect.periods[f.year].metrics[k],D.drop?.[f.year]?.[k]]);
  $('fDetails').innerHTML=`<div class="pair"><h2>${esc(meta[k].title)} <small class="mono">${k}</small></h2>${tag(meta[k].category,'green')}</div>
    <p class="hint">${esc(meta[k].formula)}</p>
    <div class="pair">${pill('fMode',[['ic','滚动 Rank IC'],['group','分组收益'],['years','年度结果']],focusMode)}${tag(trend,trend==='方向未变'?'':'warn')}</div>
    <div id="fChart"></div>
    <div class="tint spaced">${isStock?'按日均值':'按区间计算'} · ${fy==='all'?'全期':fy+' 年'}共 ${int(a.n)} 日${isStock?'，Rank IC 为正的天数占 '+pct(a.positive,1):''}。<br>最近 60 日 Rank IC <strong>${normal(now[k])}</strong>，此前 60 日 ${normal(prev[k])}。</div>
    <hr class="divider"><div class="pair"><h3>逐项剔除重训</h3>${tag(isStock?'个股跑赢模型':'大盘方向模型','blue')}</div>
    ${b?`<div class="inlineData"><div><small>完整 Brier</small>${fmt(b.full,6)}</div><div><small>剔除后 Brier</small>${fmt(b.without,6)}</div><div><small>误差变化 × 10⁴</small>${sign(b.delta)}</div></div><div class="note">方向正确率从 ${pct(b.fullAcc)} 变为 ${pct(b.accuracy)}，使用 ${int(b.n)} 条样本。</div>`:'<p class="note">待本轮实验完成后发布。</p>'}`;
  function draw(){
    plots.delete('icPlot');
    if(focusMode==='ic'){
      const series=D.effect.rolling.filter(r=>fy==='all'||r[0].startsWith(fy));
      $('fChart').innerHTML='<div id="icPlot" class="plot"></div><small>按月末取最近 60 个已到期信号日，末月截至最近有效日。</small>';
      plot('icPlot',series.map(r=>r[0]),[{base:0,label:v=>fmt(v,2),lines:[{name:'60 日 Rank IC',c:C.green,y:series.map(r=>r[1][k]),format:v=>fmt(v,4)}]}],192)
    }else if(focusMode==='group'){
      $('fChart').innerHTML=bars(a.groups,['最高组','较高组','中间组','较低组','最低组'])+`<p class="note">因子值从高到低分组，未来 5 日平均收益的首尾差为 ${diff(a.groups[0]-a.groups[4])} 个百分点。</p>`
    }else{
      $('fChart').innerHTML=table(['年份','Rank IC','首尾收益差','剔除 Δ × 10⁴'],years.map(([yr,o,ab])=>tr([yr,fmt(o.rank,4),pct(o.groups[0]-o.groups[4]),sign(ab?.delta)])).join(''))
    }
  }
  onPill('fMode',v=>{focusMode=v;draw()});draw()
 }
 $('fList').onclick=e=>{const r=e.target.closest('tr[data-key]');if(!r)return;pick(r.dataset.key);if(innerWidth<=865)$('fDetails').scrollIntoView({block:'start'})};
 pick(fk);
 $('fExport').onclick=()=>csv('因子检验-'+domain+'-'+fy,[['字段','因子','年份','有效天数','IC','Rank IC','ICIR','日Rank IC正值比','最高组','第二组','第三组','第四组','最低组','模型权重','Brier','剔除后Brier','剔除误差增量','近60日RankIC','此前60日RankIC'],...sorted.map(k=>[k,meta[k].title,fy,m[k].n,m[k].ic,m[k].rank,m[k].ir,m[k].positive,...m[k].groups,gain(k),drop?.[k].full,drop?.[k].without,drop?.[k].delta,now[k],prev[k]])]);
 $('heatHint').textContent=(isStock?'个股因子逐日计算秩相关后取均值。':'大盘因子按所选时间区间计算秩相关。')+' 横纵轴按相同编号排列，选中格子可查具体数值。';
 const cc=p[domain];let max=-1,mi=0,mj=1;
 $('heatBody').innerHTML=table(['因子 / 序号',...keys.map((_,i)=>i+1)],keys.map((k,i)=>tr([`<button data-k="${k}">${i+1}　${esc(meta[k].title)}</button>`,...cc[i].map((v,j)=>{
   if(i<j&&Math.abs(v)>max){max=Math.abs(v);mi=i;mj=j}
   return `<button data-i="${i}" data-j="${j}" aria-label="${esc(meta[k].title+'与'+meta[keys[j]].title)}" style="background:rgba(${v<0?'34,102,146':'175,62,41'},${.035+.9*Math.abs(v)});color:${Math.abs(v)>.62?'white':'#374e59'}">${v==null?'—':fmt(v,2)}</button>`
 })])).join(''),'heat');
 $('heat').querySelector('table').style.minWidth=(128+keys.length*43)+'px';
 function describe(i,j,top=false){$('heatInfo').innerHTML=`${top?'相关性绝对值最高的一对　':''}<strong>${esc(meta[keys[i]].title)} × ${esc(meta[keys[j]].title)}</strong>　秩相关系数 ${fmt(cc[i][j],5)}。相近的因子可能包含重复信息。`}
 describe(mi,mj,true);
 $('heat').onclick=e=>{const cell=e.target.closest('button');if(!cell)return;if(cell.dataset.k){pick(cell.dataset.k);$('fDetails').scrollIntoView()}else describe(+cell.dataset.i,+cell.dataset.j)};
 $('heat').onpointermove=e=>{const z=e.target.closest('[data-i]');if(!z)return untip();const i=+z.dataset.i,j=+z.dataset.j;tip(e,esc(meta[keys[i]].title+' × '+meta[keys[j]].title)+'<br>秩相关　'+fmt(cc[i][j],5))};
 $('heat').onpointerleave=untip
}
