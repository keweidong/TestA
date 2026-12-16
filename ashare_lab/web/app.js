"use strict";
const D=JSON.parse(document.getElementById("payload").textContent);
const $=id=>document.getElementById(id);
const fmt=x=>x==null?"—":Number(x).toLocaleString("zh-CN");
const pct=(x,d=2)=>x==null?"—":(100*x).toFixed(d)+"%";
const diff=(x,d=2)=> (x>0?"+":"")+(100*x).toFixed(d);
const fix=(v,d=4)=>v==null?"—":v.toFixed(d);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const ink="#0b8775",lilac="#7482bd",grid="#e6edef";
const server=location.protocol==="http:" && ["127.0.0.1","localhost"].includes(location.hostname);
const opt=(v,t)=>'<option value="'+esc(v)+'">'+esc(t)+'</option>';
const td=v=>'<td>'+v+'</td>';
const tr=vals=>'<tr>'+vals.map(td).join('')+'</tr>';
const stat=(title,num,note,hero=false)=>'<div class="stat '+(hero?'hero':'')+'"><div class="label">'+title+'</div><div class="num">'+num+'</div><small>'+note+'</small></div>';
const key=(period=$("period").value)=>$("venue").value+'_'+period;
let active=2,measure=0,page=0,visible=[],activePage="",detailId=0;
const periods=D.settings.folds.map(x=>String(x.year));
const options=D.titles.map((s,i)=>opt(i,s)).join('');
$("period").innerHTML+=periods.map(x=>opt(x,x+' 年')).join('');
$("snapshot").textContent='行情截至 '+D.build.end;
$("mode").textContent=server?"本地服务已连接":"离线快照";
$("stockModel").innerHTML=options;
$("stockModel").value="2";
$("industry").innerHTML=opt("","全部行业")+[...new Set(D.stocks.map(r=>r[3]))].sort((a,b)=>a.localeCompare(b,"zh-CN")).map(v=>opt(v,v)).join('');
function download(name,content,type){
  const url=URL.createObjectURL(new Blob([content],{type}));
  const link=document.createElement('a');link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1500);
}
function csv(name,rows){
  const quote=val=>{let s=String(val??"");if(typeof val==="string"&&/^[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
  download(name,"\uFEFF"+rows.map(row=>row.map(quote).join(",")).join("\r\n"),"text/csv;charset=utf-8");
}
function showTip(event,html){
  const t=$('tip');t.innerHTML=html;t.hidden=false;
  t.style.left=Math.max(6,Math.min(innerWidth-t.offsetWidth-8,event.clientX+13))+'px';
  t.style.top=Math.max(6,Math.min(innerHeight-t.offsetHeight-8,event.clientY+12))+'px';
}
function hideTip(){$("tip").hidden=true}
const line=(x,y,xx,yy,color=grid,wd=1,dash="")=>'<line x1="'+x+'" x2="'+xx+'" y1="'+y+'" y2="'+yy+'" stroke="'+color+'" stroke-width="'+wd+'" stroke-dasharray="'+dash+'"/>';
const txt=(x,y,s,align='start')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+align+'">'+esc(s)+'</text>';
const dot=(x,y,r,c,more="")=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'" '+more+'/>';
function chart(host,width,height,markup,title){
  host.innerHTML='<svg role="img" aria-label="'+esc(title)+'" width="100%" height="'+height+'" viewBox="0 0 '+width+' '+height+'">'+markup+'</svg>';
  host.onpointerleave=hideTip;
}
function trend(res){
  const h=$("trend"),w=h.clientWidth,H=h.clientHeight;
  if(!w)return;
  const rows=res.months,fmtVal=measure?v=>fix(v):v=>pct(v,1);
  const pts=rows.map(row=>[row[2+active*3+measure],row[5+measure]]);
  const all=pts.flat(),min=Math.min(...all),max=Math.max(...all);
  const step=measure?.01:.05,lo=Math.max(0,Math.floor((min-.005)/step)*step),hi=Math.ceil((max+.005)/step)*step;
  const l=measure?53:43,top=12,bottom=H-31,ww=w-l-15;
  const X=i=>l+i*ww/Math.max(1,pts.length-1),Y=v=>bottom-(bottom-top)*(v-lo)/(hi-lo);
  let svg="";
  for(let j=0;j<=4;j++){
    const yy=lo+(hi-lo)*j/4;
    svg+=line(l,Y(yy),w-12,Y(yy))+txt(l-8,Y(yy)+4,measure?yy.toFixed(3):pct(yy,1),'end');
  }
  const ticks=Math.min(Math.max(2,Math.floor(ww/76)),rows.length);
  for(let i=0;i<ticks;i++){
    const j=Math.round(i*(rows.length-1)/Math.max(ticks-1,1));
    svg+=txt(X(j),H-8,rows[j][0].replace("-","."),i===0?"start":i===ticks-1?"end":"middle");
  }
  for(let k of [1,0]){
    const d=pts.map((p,i)=>(i===0?"M":"L")+X(i).toFixed(2)+" "+Y(p[k]).toFixed(2)).join(" ");
    svg+='<path d="'+d+'" stroke="'+(k?lilac:ink)+'" fill="none" stroke-width="'+(k?1.9:2.45)+'" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="'+(k?"4 4":"none")+'"/>';
    pts.forEach((p,i)=>{if(i===pts.length-1||pts.length<20)svg+=dot(X(i),Y(p[k]),k?2.8:3.25,k?lilac:ink)});
  }
  svg+='<g id="guide"></g>';
  chart(h,w,H,svg,'每月'+(measure?'Brier 分数':'方向准确率')+'的联合与单股对照');
  h.onpointermove=e=>{
    let j=Math.max(0,Math.min(rows.length-1,Math.round((e.clientX-h.getBoundingClientRect().left-l)/ww*(rows.length-1))));
    $("guide").innerHTML=line(X(j),top,X(j),bottom,"#89999d",1,"3 3")+dot(X(j),Y(pts[j][1]),4,lilac)+dot(X(j),Y(pts[j][0]),4,ink);
    showTip(e,'<b>'+rows[j][0]+'</b>　'+fmt(rows[j][1])+' 条<br>'+D.titles[active]+'　'+fmtVal(pts[j][0])+'<br>单股对照　'+fmtVal(pts[j][1]));
  };
  h.onpointerleave=()=>{hideTip();$("guide").replaceChildren()};
}
function calib(res){
  const h=$('calib'),w=h.clientWidth,H=h.clientHeight;
  if(!w)return;
  const bins=res.models[active].bins;
  const l=43,t=15,b=H-35,right=w-16;
  const lo=Math.max(0,Math.floor((Math.min(.4,...bins.flatMap(r=>[r[2],r[3]]))-.01)*10)/10);
  const hi=Math.min(1,Math.ceil((Math.max(.6,...bins.flatMap(r=>[r[2],r[3]]))+.01)*10)/10);
  const X=v=>l+(right-l)*(v-lo)/(hi-lo),Y=v=>b-(b-t)*(v-lo)/(hi-lo);
  let svg="";
  for(let i=0;i<=4;i++){
    const v=lo+(hi-lo)*i/4;
    svg+=line(l,Y(v),right,Y(v))+txt(l-7,Y(v)+4,pct(v,1),'end')+txt(X(v),b+18,pct(v,1),i==4?"end":"middle");
  }
  svg+=line(l,b,right,t,"#86979e",1.4,"5 5");
  const dots=bins.map(([band,n,mean,obs])=>[X(mean),Y(obs),n,mean,obs]);
  const largest=Math.max(...dots.map(r=>r[2]));
  for(const [x,y,n] of dots)svg+=dot(x,y,3+Math.sqrt(n/largest)*7,ink,'opacity=".86"');
  chart(h,w,H,svg,'横轴为预测概率，纵轴为实际上涨频率，圆点大小代表样本数');
  h.onpointermove=e=>{
    const q=h.getBoundingClientRect(),px=e.clientX-q.left,py=e.clientY-q.top;
    const dist=r=>Math.hypot(px-r[0],py-r[1]);
    const r=dots.reduce((a,b)=>dist(a)<dist(b)?a:b);
    showTip(e,"预测 "+pct(r[3])+"<br>实际上涨 "+pct(r[4])+"<br>"+fmt(r[2])+" 个样本");
  };
  $("calibInfo").innerHTML="横轴为平均预测，纵轴为实际上涨率。圆点越大，样本越多。";
}
function spanCI(m,j=0){
 const c=m.ci?.[j];if(!c)return "样本较少";
 const show=j?v=>(v>0?"+":"")+v.toFixed(5):v=>diff(v);
 return "["+show(c[0])+", "+show(c[1])+"]"+(j?"":" 个百分点");
}
function metricsTable(z){
  return z.models.map((m,i)=>'<tr class="'+(i===active?'focus':'')+'">'+td(D.titles[i])+td(pct(m.acc))+td(i===1?'基准':'<span class="'+(m.acc>z.models[1].acc?'up':'down')+'">'+diff(m.acc-z.models[1].acc)+' 个百分点</span>')+td(fix(m.bs,5))+td(fix(m.loss,5))+td(i===1?'—':spanCI(m))+'</tr>').join('');
}
function draw(){
  hideTip();
  for(const opt of $('period').options)opt.disabled=!D.overview[key(opt.value)];
  for(const opt of $('venue').options)opt.disabled=!D.overview[opt.value+'_'+$('period').value];
  const z=D.overview[key()];
  if(!z){$('period').value='0';$('venue').value='ALL';return draw()}
  const a=z.models[active],b=z.models[1],d=a.acc-b.acc,ds=a.bs-b.bs;
  const naive=1-z.up/z.n;
  $('baseNote').innerHTML='<span>始终预测未涨的准确率为 <b>'+pct(naive)+'</b></span><span>所选模型相差 <b>'+diff(a.acc-naive)+' 个百分点</b></span><span>固定报 50% 的 Brier 为 <b>0.25000</b></span>';
  $('recallRows').innerHTML=z.models.map((m,i)=>tr([D.titles[i],pct(m.positive_rate),pct(m.tpr),pct(m.tnr),pct(m.balanced)])).join('')+tr(['始终预测未涨','0%','0%','100%','50%']);
  $('models').innerHTML=[2,3,4,0].map(i=>'<button data-model="'+i+'" aria-pressed="'+(i===active)+'" class="'+(i===active?'on':'')+'">'+D.titles[i]+'</button>').join('');
  $("kpis").innerHTML=stat('方向准确率',pct(a.acc),'单股对照　'+pct(b.acc),true)+stat('与单股准确率之差',diff(d),'百分点 · '+(a.ci?(a.ci[0][0]>0?'区间高于零':a.ci[0][1]<0?'区间低于零':'区间包含零'):'样本有限'))+stat('Brier 概率误差 ↓',fix(a.bs,5),'较单股'+(ds<0?'低 ':'高 ')+fix(Math.abs(ds),5))+stat('同样本预测数',fmt(z.n),fmt(z.dates)+' 个交易日 · 上涨 '+pct(z.up/z.n,1));
  $('sized').textContent=z.first+' 至 '+z.end+' · 按信号日统计';
  $('modelRows').innerHTML=metricsTable(z);
  $('lineTitle').textContent=measure?'月度 Brier 分数':'月度方向准确率';
  $('trendKeys').innerHTML='<span>'+D.titles[active]+'</span><span>单股 · 5 因子</span>';
  $('interval').innerHTML='相对单股的'+(measure?' Brier 差':'准确率差')+'，95% 参考区间　<b>'+spanCI(a,measure)+'</b>';
  const years=periods.map(y=>[y,D.overview[key(y)]]).filter(v=>v[1]);
  $('yearCards').innerHTML='<article class="card"><div class="row"><h2>各年度表现</h2><span class="muted">'+D.titles[active]+'　·　'+$('venue').selectedOptions[0].text+'</span></div><div class="scroll"><table><thead><tr><th>测试年度</th><th>配对数</th><th>实际上涨率</th><th>所选准确率</th><th>单股准确率</th><th>差值（百分点）</th><th>所选 Brier</th></tr></thead><tbody>'+years.map(([yr,u])=>tr([yr,fmt(u.n),pct(u.up/u.n),pct(u.models[active].acc),pct(u.models[1].acc),diff(u.models[active].acc-u.models[1].acc),fix(u.models[active].bs,5)])).join('')+'</tbody></table></div></article>';
  trend(z);calib(z);
}
$('models').onclick=e=>{if(e.target.dataset.model){active=Number(e.target.dataset.model);draw()}};
$('metric').onclick=e=>{if(e.target.dataset.m){measure=+e.target.dataset.m;for(const c of $('metric').children)c.classList.toggle('on',+c.dataset.m===measure);draw()}};
$('period').onchange=$('venue').onchange=draw;
$('exportScores').onclick=()=>{
 const z=D.overview[key()];csv('模型对照_'+key()+'.csv',[['方法','样本数','准确率','相对单股准确率差','Brier','对数损失','准确率差95%区间','平衡准确率','上涨识别率','未涨识别率','始终预测未涨准确率'],...z.models.map((m,i)=>[D.titles[i],z.n,m.acc,m.acc-z.models[1].acc,m.bs,m.loss,spanCI(m),m.balanced,m.tpr,m.tnr,1-z.up/z.n])]);
};
const nameModel=i=>D.titles[i];
function ratio(r,i){return r[6]?r[14+i][0]/r[6]:null}
function pageStocks(reset=false){
  hideTip();
  if(reset)page=0;
  const term=$('search').value.trim().toLowerCase(),ex=$('stockVenue').value,ind=$('industry').value,status=$('stockStatus').value;
  const j=+$('stockModel').value;
  visible=D.stocks.map((r,i)=>i).filter(i=>{
    const r=D.stocks[i];
    return (!term||(r[1]+r[0]).toLowerCase().includes(term))&&(ex==='ALL'||r[0].endsWith(ex))&&(!ind||ind===r[3])&&
    (status==='any'||r[4]===status||status==='matched'&&r[6]>0||status==='missing'&&!r[5]);
  });
  const total=Math.max(1,Math.ceil(visible.length/16));
  page=Math.min(page,total-1);
  $('stockCount').textContent=fmt(visible.length)+' 只证券';
  $('pages').textContent=(page+1)+' / '+total;
  $('prev').disabled=page<=0;$('next').disabled=page+1>=total;
  $('stockRows').innerHTML=visible.slice(page*16,page*16+16).map(i=>{
    let r=D.stocks[i],stale=r[8]!==D.build.end;
    return '<tr data-id="'+i+'">'+td('<button class="up">'+esc(r[1])+'</button><span class="sub">'+r[0]+'</span>')+td(esc(r[3]))+td(fmt(r[5]))+td(fmt(r[6]))+td(pct(ratio(r,1)))+td(pct(ratio(r,j)))+td(pct(r[9+j]))+td('<span class="'+(stale?'down':'')+'">'+(r[8]||'—')+'</span>')+'</tr>';
  }).join('')||'<tr><td colspan="8">未找到对应股票，请更换筛选条件。</td></tr>';
}
for(let k of ['industry','stockModel','stockVenue','stockStatus','search'])$(k).oninput=()=>pageStocks(true);
$('prev').onclick=()=>{page--;pageStocks()};
$('next').onclick=()=>{page++;pageStocks()};
$('exportStocks').onclick=()=>{
  const j=+$('stockModel').value;
  csv('个股查询.csv',[['名称','证券代码','板块','行业','日线条数','配对数','单股准确率',nameModel(j)+'准确率','上次预测日期','上次上涨概率'],
  ...visible.map(i=>{const r=D.stocks[i];return [r[1],r[0],r[2],r[3],r[5],r[6],ratio(r,1),ratio(r,j),r[8],r[9+j]]})]);
};
$('stockRows').onclick=e=>{const el=e.target.closest('tr[data-id]');if(el)showStock(+el.dataset.id)};
$('closeDetail').onclick=()=>$('detail').close();
async function showStock(i){
  const r=D.stocks[i];detailId=i;
  $('detailTitle').textContent=r[1]+'　'+r[0];
  const rows=D.titles.map((s,j)=>tr([s,pct(ratio(r,j)),r[6]?fix(r[14+j][1]/r[6],5):'—',pct(r[9+j])])).join('');
  $('detailBody').innerHTML='<p>'+esc(r[2])+' · '+esc(r[3])+' · '+(r[4]==='D'?'已退市':'在市')+'　｜　末次预测 '+(r[8]||'暂无')+'</p><div class="smallstats"><div>日线数<b>'+fmt(r[5])+'</b></div><div>配对数<b>'+fmt(r[6])+'</b></div><div>实际上涨率<b>'+pct(r[6]?r[7]/r[6]:null)+'</b></div></div><div class="scroll"><table><thead><tr><th>模型</th><th>准确率</th><th>Brier</th><th>末次上涨概率</th></tr></thead><tbody>'+rows+'</tbody></table></div><p class="foot">配对样本不足时准确率留空。末次概率是当时可用的数据估计，尚未到期的预测不计入测试。</p><div id="detailsExtra"></div>';
  $('detail').showModal();
  if(!server){$('detailsExtra').innerHTML='<p class="foot">运行本地研究台可查阅每日预测明细与因子值。</p>';return}
  $("detailsExtra").textContent='正在查询本地数据库…';
  try{
    const result=await fetch('/api/stock?symbol='+encodeURIComponent(r[0]));
    if(!result.ok)throw Error();
    const o=await result.json();
    if(detailId!==i)return;
    const section=o.recent.length?'<h3 style="margin-top:20px">近期逐日预测</h3><div class="scroll"><table><thead><tr><th>信号日</th><th>联合 5 因子</th><th>扩展逻辑</th><th>LightGBM</th><th>实际 5 日收益</th></tr></thead><tbody>'+o.recent.map(x=>tr([x[0],pct(x[1]),pct(x[2]),pct(x[3]),x[4]==null?'待定 / 缺值':pct(x[4])])).join('')+'</tbody></table></div>':'';
    $('detailsExtra').innerHTML=section+(o.features?'<h3 style="margin-top:20px">末次因子快照 · '+r[8]+'</h3><table class="detailTable"><tbody>'+D.features.map(f=>tr([f.title,f.formula,fix(o.features[f.feature],5)])).join('')+'</tbody></table>':'');
  }catch(e){$('detailsExtra').textContent='数据库明细暂时不可用。'}
}
const groupList=[...new Set(D.features.map(f=>f.category))];
function factors(){
  $('modules').innerHTML=groupList.map((group,i)=>{
    const list=D.features.filter(f=>f.category===group);
    const rows=list.map(f=>'<label class="feature"><input type="checkbox" value="'+esc(f.feature)+'" '+(D.settings.fields.includes(f.feature)?'checked':'')+'><span><b>'+esc(f.title)+'</b>'+(f.baseline?' · 对照':'')+'<small>'+esc(f.formula)+'</small></span><span class="value">'+pct(f.gain,1)+'</span></label>').join('');
    return '<details '+(i<2?'open':'')+'><summary>'+esc(group)+'<span></span></summary><div class="moduleTop"><button class="allSwitch">切换本组</button><span>参考树分裂增益</span></div>'+rows+'</details>';
  }).join('');
  $('trialHint').textContent=server?'本地计算，试验结果与参考结果独立保存。':'可导出配置。双击“启动研究台.cmd”可直接重训和查看个股明细。';
  $('run').textContent=server?'开始重训':'导出重训配置';
  $('exportConfig').hidden=!server;updateSelection();
}
const selected=()=>[...$('modules').querySelectorAll('input:checked')].map(c=>c.value);
function updateSelection(){
  const count=selected().length;
  $('countFactor').textContent='已启用 '+count+' / '+D.features.length+' 个因子';
  $('run').disabled=!count||training;
  for(const el of $('modules').querySelectorAll('details'))el.querySelector('summary span').textContent=el.querySelectorAll(':checked').length+' / '+el.querySelectorAll('input').length;
}
let training=false;
$('modules').onchange=updateSelection;
$('modules').onclick=e=>{
 if(!e.target.closest('.allSwitch'))return;
 const el=e.target.closest('details'),boxes=[...el.querySelectorAll('input')],all=boxes.every(c=>c.checked);
 boxes.forEach(c=>c.checked=!all);updateSelection();
};
$('restore').onclick=factors;
$('exportConfig').onclick=()=>download('factors.json',JSON.stringify({fields:selected()},null,2),'application/json');
function status(t){$('runStatus').textContent=t;$('runStatus').className='status'}
function trialReport(record){
  const u=record.overview.ALL_0;
  $('trialResult').innerHTML='<article class="card"><h2>重训结果 · '+record.settings.fields.length+' 个因子</h2><p>沪深京全部年份 · '+fmt(u.n)+' 个相同样本 · '+esc(record.settings.created.replace("T"," "))+'</p><div class="scroll"><table><thead><tr><th>模型</th><th>准确率</th><th>相对单股</th><th>Brier</th><th>对数损失</th><th>差值区间</th></tr></thead><tbody>'+metricsTable(u)+'</tbody></table></div><p class="foot">配置与预测结果保存在 data/trials/'+esc(record.id)+'。本次实际采用 '+record.settings.fields.map(k=>esc(D.features.find(f=>f.feature===k)?.title||k)).join('、')+'。</p></article>';
}
async function monitorJob(){
  try{
    const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw Error();
    const j=await r.json();training=j.state==='running';updateSelection();
    status(j.note||'');
    if(training)setTimeout(monitorJob,4000);
    else if(j.result)trialReport(j.result);
  }catch(e){training=false;updateSelection();status('本地服务未连接。请重新打开启动脚本。')}
}
$('run').onclick=async()=>{
  if(!server){$('exportConfig').click();status('请把下载的 factors.json 作为重训配置使用。');return}
  if(!selected().length||training)return;
  training=true;updateSelection();status('正在准备独立训练…');
  try{
   const r=await fetch('/api/train',{method:'POST',headers:{'Content-Type':'application/json','X-Lab-Request':'train'},body:JSON.stringify({fields:selected()})});
   if(!r.ok)throw Error();monitorJob();
  }catch(e){training=false;updateSelection();status('无法开始重训。请检查本地服务和配置，或等待当前训练结束。')}
};
function quality(){
 const b=D.build;
 $('qSubtitle').textContent=b.start+' 至 '+b.end+'，交易日历取自沪深 300。证券清单含区间内退市公司。';
 const folds=D.settings.folds;
 $('qualityBody').innerHTML='<div class="kpis">'+stat('已入库证券',fmt(b.symbols),'区间清单 '+fmt(b.universe)+' 只',true)+stat('个股日线',fmt(b.bars),fmt(b.calendar)+' 个交易日')+stat('有效因子行',fmt(D.n_factors),D.features.length+' 个因子 · '+groupList.length+' 个模块')+stat('配对测试股票',fmt(D.npaired),'联合测试覆盖 '+fmt(D.ntest)+' 只')+'</div>'+
  '<article class="card"><h2>市场覆盖</h2><div class="scroll"><table><thead><tr><th>市场</th><th>区间清单</th><th>有行情</th><th>其中已退市</th><th>日线条数</th></tr></thead><tbody>'+D.groups.map(g=>tr([g.exchange+' · '+g.market,fmt(g.target_n),fmt(g.ingested),fmt(g.retired),fmt(g.n)])).join('')+'</tbody></table></div><p class="foot">'+(b.missing.length?'缺行情　'+b.missing.map(esc).join('、'):'区间清单中每个代码都有行情。')+'　有行情不代表逐日无缺口，停牌、新股和退市会改变样本数。</p></article>'+
  '<article class="card"><h2>滚动训练时间表</h2><div class="scroll"><table><thead><tr><th>测试年度</th><th>训练标签截至</th><th>校准期（含到期）</th><th>训练股票数</th><th>训练样本</th><th>校准样本</th><th>预测条数</th></tr></thead><tbody>'+folds.map(x=>tr([x.year,x.train_end,x.cal_start+" 至 "+x.cal_end,fmt(x.n_companies),fmt(x.n_train),fmt(x.n_cal),fmt(x.n_test)])).join('')+'</tbody></table></div><p class="foot">训练集按年扩展。训练和校准均丢弃跨界的 5 日标签，预测条数包括未到期及无法结算的样本。</p></article>'+
  '<div class="two"><article class="card notes"><h2>原始数据与质量</h2><p><strong>数据来源　</strong><a href="https://money-tree.eyunzhu.com/" target="_blank" rel="noreferrer">MoneyTree</a> 证券清单、腾讯证券日线和沪深 300。行业名和证券简称来自清单快照，仅供查询，不参与训练。</p><p><strong>事件处理　</strong>标记公司事件 '+fmt(b.events)+' 条，无法可靠还原的 '+fmt(b.unknown_events)+' 条。剔除零量或异常日线 '+fmt(b.flags)+' 条。除权参考价据公开的分红送转记录近似计算，历史数据可能有修订。</p><p><strong>缺口　</strong>只使用当日和此前的市场数据，预测日需要连续 20 个日收益。没有第 5 日终价、跨过未解析事件或尚未到期的预测不参与评分。</p></article>'+
  '<article class="card notes"><h2>如何理解结果</h2><p><strong>单独比较联合训练　</strong>两组使用相同的 1、5、20 日涨幅、波动与相对成交量。再叠加全部模块，分别估计扩展逻辑回归与 LightGBM。</p><p><strong>公平比较　</strong>单股至少需要 240 个训练和 80 个校准样本，且两段都包含正负结果。新股可以参与联合预测，配对不足时不计入对照。</p><p><strong>不确定性　</strong>同一交易日的股票成组保留，循环重抽连续 20 天的结果。固定历史预测，区间未包含模型重训、历史修订或未来市场结构变化。</p></article></div>';
}
function renderAudit(){
  const a=D.audit;
  if(!a)return;
  const q=a.source_crosscheck,live=a.totals.filter(v=>v.list_status==='L').reduce((s,v)=>s+v.present,0);
  const intro=document.createElement('article');
  intro.className='card notes';
  intro.innerHTML='<h2>交易日与价格复核</h2><p>在市 '+fmt(live)+' 只股票全部收录，末日有 '+fmt(a.last_day)+' 条行情。另有 '+fmt(D.build.symbols-live)+' 只已退市股票在研究期内有行情。北交所仅从 2021 年 11 月 15 日起统计。证券档案中无日线的代码不参加建模。</p>'+
   '<p>对照 MoneyTree 的 '+q.days+' 个交易日，匹配 '+fmt(q.matched)+' 条收盘价，超过半分钱容差的差异有 '+fmt(q.mismatched)+' 条。此项只核验原始收盘价，不验证所有公司事件。</p>'+
   '<p>每只股票首尾记录间共有 '+fmt(a.stock_gaps)+' 个没有行情的交易日，可能因停牌或数据缺口造成。未强行补齐。'+fmt(a.unknown_ends)+' 条日线没有可用的 5 日标签。</p>';
  $('qualityBody').insertBefore(intro,$('qualityBody').children[1]);
}
function navigate(){
 const target=location.hash.slice(1);activePage=['compare','stock','factors','quality'].includes(target)?target:'compare';
 for(const s of document.querySelectorAll("main>section"))s.hidden=s.id!==activePage;
 for(const b of document.querySelectorAll('nav button'))b.classList.toggle('on',b.dataset.page===activePage);
 if(activePage==='compare')draw();
 if(activePage==='stock')pageStocks();
 if(activePage==='factors'&&server&&!training)monitorJob();
 hideTip();window.scrollTo(0,0);
}
$('nav').onclick=e=>{if(e.target.dataset.page)location.hash=e.target.dataset.page};
window.addEventListener('hashchange',navigate);
window.addEventListener('resize',()=>{if(activePage==='compare'){const z=D.overview[key()];if(z){trend(z);calib(z)}}});
factors();quality();renderAudit();navigate();
