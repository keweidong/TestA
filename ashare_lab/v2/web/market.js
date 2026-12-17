let asof=last.d,windowN=242,bucketMode='rate',marketYear='all';
const cacheDay=new Map([[last.d,D.ranks]]);
async function loadDay(d){
 if(!cacheDay.has(d)){
   const rows=await api('ranks',{date:d});
   if(cacheDay.size>6)cacheDay.delete([...cacheDay.keys()][1]);
   cacheDay.set(d,rows)
 }
 return cacheDay.get(d)
}
const groupsLabel=['前 20%','20–40%','40–60%','60–80%','后 20%'];
function marketView(){
 const j=days.indexOf(asof),cur=daily[j],prev=daily[j-1];
 const segment=daily.slice(Math.max(0,j-29),j+1);
 $('market').innerHTML=head('市场总览','大盘和个股独立预测 · 收盘后生成未来 5 个交易日的信号',dateBar('m',asof))+
 `<div class="kpis">
 ${kpi('沪深 300 收盘',cur.ix.toLocaleString('zh-CN',{minimumFractionDigits:2}),prev?'较前日　'+signed(cur.ix/prev.ix-1):'价格指数','',spark(segment.map(d=>d.ix)))}
 ${kpi('大盘上涨概率',pct(cur.p),'沪深 300 · 未来 5 日','main',spark(segment.map(d=>d.p),'#7be2cb'))}
 ${kpi('当日上涨家数占比',pct(cur.width),'按有效个股日收益统计','',spark(segment.map(d=>d.width),C.blue))}
 ${kpi('纳入排行',int(cur.n)+'<span>只</span>',`<a class="link" href="#rank" id="openRanks">查看当日全市场排行 →</a>`)}
 </div>
 <div class="split">
  <article class="card">
   <div class="pair"><h2>大盘走势与预测</h2>${pill('mWindow',[[60,'近 60 日'],[242,'近 1 年'],[9999,'全部']],windowN)}</div>
   ${legend([['沪深 300 收盘点位',C.green],['未来 5 日上涨概率',C.blue]])}
   <div id="mPlot" class="plot"></div>
   <div class="pair note"><span id="mRange"></span><span>虚线表示上涨概率 50%</span></div>
  </article>
  <article class="card bucket">
   <div class="pair"><h2>个股分组表现</h2>${pill('bucketMode',[['rate','上涨率'],['return','收益率']],bucketMode)}</div>
   <p class="hint">每天按跑赢概率从高到低分为五组，比较未来 5 日实际表现。</p>
   <div class="bars" id="buckets"></div><div class="tint" id="spread"></div>
  </article>
 </div>
 <article class="card">
   <div class="pair"><h2>样本外预测检验</h2>${select('modelYear',yearOpts,marketYear,'检验年份')}</div>
   <div id="modelTable"></div>
   <p class="note">方向正确率以预测概率大于 50% 判为正例。Brier 衡量概率误差，越低越好，固定报 50% 的误差为 0.25。跑赢指未来收益严格超过同期有结果股票的中位数。</p>
   <details class="spaced"><summary>对照第一版 · 同一批个股上涨预测</summary>
   <p>全期 ${int(D.comparison.counts.known)} 条共同记录，第一版的 25 因子 LightGBM 与第二版的 20 因子上涨模型逐条比较。这里使用所有可用的联合预测，第一版首页还要求有单股模型预测，因此样本数不同。</p>
   ${table(['全期指标','第一版','第二版','变化','变化的 95% 区间'],[['准确率','accuracy',v=>pct(v)],['Brier','brier',v=>fmt(v,6)]].map(([n,k,f])=>{const v=D.comparison[k];const delta=x=>k==='accuracy'?diff(x)+' 个百分点':normal(x,6);return tr([n,f(v.v1),f(v.v2),delta(v.delta),v.ci.map(delta).join(' 至 ')])}).join(''))}
   <p>按连续 20 个交易日分块重抽样 2,000 次，保留同日横截面。两个差值区间均包含零，尚未显示稳定的绝对方向改善。跑赢概率属于另外一个预测目标。</p></details>
 </article>
 <article class="card">
   <div class="pair"><h2>当日个股排行 <small>${asof}</small></h2><a href="#rank" class="link" id="moreRanks">全部 ${int(cur.n)} 只 →</a></div>
   <div id="marketLeaders"><p class="hint">加载排行…</p></div>
 </article>`;
 dateEvents('m',v=>{asof=v;marketView()});
 $('moreRanks').onclick=$('openRanks').onclick=()=>{resetRanks(asof)};
 function trend(){
   const part=daily.slice(Math.max(0,j-windowN+1),j+1);
   $('mRange').textContent=part[0].d+' 至 '+asof;
   plot('mPlot',part.map(x=>x.d),[
    {ratio:.57,ticks:3,label:v=>fmt(v,0),lines:[{name:'沪深 300',c:C.green,y:part.map(d=>d.ix),format:v=>fmt(v),fill:true}]},
    {ratio:.43,ticks:2,base:.5,label:v=>pct(v,0),lines:[{name:'预测上涨概率',c:C.blue,y:part.map(d=>d.p),format:v=>pct(v)}]}
   ],272)
 }
 function results(){
    const group=daily.filter(d=>d.groups&&(marketYear==='all'||d.d.startsWith(marketYear)));
    const k=bucketMode==='rate'?1:0;
    const means=groupsLabel.map((_,i)=>avg(group.map(d=>d.groups[i][k])));
    $('buckets').innerHTML=bars(means,groupsLabel,bucketMode);
    $('spread').innerHTML=`<strong>${diff(means[0]-means[4])}</strong><span>首尾组${k?'上涨率':'收益率'}差（百分点）<br>${marketYear==='all'?'全期':marketYear+' 年'} · ${int(group.length)} 个信号日等权</span>`;
    const m=marketYear==='all'?D.overall:D.folds.find(f=>String(f.year)===marketYear);
    $('modelTable').innerHTML=table(['预测目标','模型','已到期样本','正例比例','方向正确率','始终判负例','Brier ↓'],
      [['沪深 300 上涨','市场逻辑回归',m.market],['个股上涨','上涨 LightGBM',m.up],['个股跑赢中位数','相对强弱 LightGBM',m.beat]].map(([l,t,a])=>tr([`<strong>${l}</strong>`,t,int(a.n),pct(a.rate),`<b>${pct(a.acc)}</b>`,pct(1-a.rate),fmt(a.brier,6)])).join(''));
 }
 $('modelYear').onchange=e=>{marketYear=e.target.value;results()};
 onPill('mWindow',k=>{windowN=+k;trend()});onPill('bucketMode',k=>{bucketMode=k;results()});
 trend();results();
 const date=asof;
 loadDay(date).then(x=>{
  if(asof!==date||!$('marketLeaders'))return;
  $('marketLeaders').innerHTML=rankTable(x.slice(0,5),false);
  bindStocks($('marketLeaders'),x,date)
 }).catch(()=>{if($('marketLeaders'))$('marketLeaders').innerHTML='<p class="note">未能加载该日榜单，请检查本地服务。</p>'});
}
