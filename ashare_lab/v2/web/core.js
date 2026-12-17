const $=id=>document.getElementById(id), all=(s,root=document)=>Array.from(root.querySelectorAll(s));
const D=JSON.parse($('payload').textContent),daily=D.daily, last=daily.at(-1), days=daily.map(x=>x.d);
const live=['http:','https:'].includes(location.protocol), meta=Object.fromEntries(D.meta.map(o=>[o.feature,o]));
const C={green:'#087a6b',blue:'#526dc7',grey:'#7c929e',red:'#c35343'};
const esc=s=>String(s??'').replace(/[&<>"']/g,v=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[v]));
const avg=x=>x.reduce((a,b)=>a+b,0)/x.length, fmt=(x,d=2)=>x==null?'—':Number(x).toFixed(d);
const int=x=>x==null?'—':Number(x).toLocaleString('zh-CN',{maximumFractionDigits:0});
const pct=(x,d=2,s=false)=>x==null?'—':(s&&x>0?'+':'')+fmt(x*100,d)+'%';
const signed=x=>`<span class="${x>0?'up':x<0?'down':''}">${pct(x,2,true)}</span>`;
const diff=(x,d=2)=>x==null?'—':(x>0?'+':'')+fmt(x*100,d);
const svg=(path)=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
const icons={
market:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
rank:'<path d="M3 19h18M5 15V9h4v6m1 0V4h4v11m1 0v-4h4v4"/>',
factor:'<path d="M3 17V7m6 14V3m6 14V7m6 14V3M1 11h4m2 5h4m2-6h4m2 4h4"/>',
backtest:'<path d="M4 3v17h17M8 15l4-6 4 3 5-7m-5 0h5v5"/>',
sliders:'<path d="M4 5h16M4 12h16M4 19h16"/><circle cx="9" cy="5" r="2" fill="#0d3033"/><circle cx="15" cy="12" r="2" fill="#0d3033"/><circle cx="7" cy="19" r="2" fill="#0d3033"/>',
info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.5"/>',open:'<path d="M7 17 18 6M7 6h11v11"/>'};
const head=(title,intro,actions='')=>`<div class="heading"><div><h1>${title}</h1><p class="intro">${intro}</p></div>${actions}</div>`;
const btn=(id,label,cls='btn')=>`<button type="button" id="${id}" class="${cls}">${label}</button>`;
const tag=(s,c='')=>`<span class="tag ${c}">${s}</span>`;
const opts=(pairs,v)=>pairs.map(it=>{const [k,text]=Array.isArray(it)?it:[it,it];return `<option value="${esc(k)}"${String(k)===String(v)?' selected':''}>${esc(text)}</option>`}).join('');
const select=(id,choices,v,aria)=>`<select id="${id}" aria-label="${esc(aria||id)}">${opts(choices,v)}</select>`;
const control=(id,title,choices,v,cls='')=>`<label class="${cls}">${title}${select(id,choices,v,title)}</label>`;
const pill=(id,choices,value)=>`<div class="pill" id="${id}">${choices.map(([v,text])=>`<button type="button" data-key="${v}" class="${value==v?'on':''}" aria-pressed="${value==v}">${text}</button>`).join('')}</div>`;
function onPill(id,fn){$(id).onclick=e=>{const b=e.target.closest('[data-key]');if(!b)return;all('button',$(id)).forEach(v=>{v.classList.toggle('on',v===b);v.setAttribute('aria-pressed',v===b)});fn(b.dataset.key)}}
const table=(columns,body,id='')=>`<div class="table" ${id?'id="'+id+'"':''}><table><thead><tr>${columns.map(s=>`<th>${s}</th>`).join('')}</tr></thead><tbody>${body||`<tr><td colspan="${columns.length}">没有符合条件的记录</td></tr>`}</tbody></table></div>`;
const tr=(cells,attrs='')=>`<tr ${attrs}>${cells.map(s=>`<td>${s}</td>`).join('')}</tr>`;
const kpi=(l,v,desc,cls='',spark='')=>`<div class="kpi ${cls}"><div class="lbl">${l}</div>${spark}<b>${v}</b><small>${desc}</small></div>`;
const stats=items=>`<div class="stats">${items.map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')}</div>`;
const legend=items=>`<div class="legend">${items.map(([k,c])=>`<span style="--c:${c}">${k}</span>`).join('')}</div>`;
function spark(y,color=C.green){
 if(y.length<2)return '';
 const lo=Math.min(...y),di=Math.max(...y)-lo||1;
 return `<svg class="spark" viewBox="0 0 90 32" aria-hidden="true"><polyline points="${y.map((v,i)=>fmt(i*88/(y.length-1),1)+','+fmt(29-26*(v-lo)/di,1)).join(' ')}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linejoin="round"/></svg>`;
}
function bars(values,labels,mode='return'){
 const hi=Math.max(.0001,...values.map(v=>Math.abs(v))),two=mode!=='rate';
 return values.map((x,i)=>{const width=two?48*Math.abs(x)/hi:Math.max(0,Math.min(100,x*100));const left=two?(x<0?50-width:50):0;
 return `<div class="barRow"><span>${labels[i]}</span><div class="rail">${two?'<i style="left:50%;background:#869fad;width:1px"></i>':''}<i style="left:${left}%;width:${width}%;background:${two?(x<0?C.green:C.red):['#087666','#379687','#6aaba0','#92bdb6','#b1cdca'][i]}"></i></div><b>${pct(x,2,two)}</b></div>`}).join('');
}
let timer;function toast(msg){$('toast').textContent=msg;$('toast').hidden=false;clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,3500)}
function tip(e,html){const a=$('tip');a.innerHTML=html;a.hidden=false;
 a.style.left=Math.max(6,Math.min(innerWidth-a.offsetWidth-10,e.clientX+14))+'px';
 a.style.top=Math.max(8,Math.min(innerHeight-a.offsetHeight-10,e.clientY+14))+'px'}
const untip=()=>{$('tip').hidden=true};
function modal(title,html){untip();$('dialogTitle').textContent=title;$('dialogBody').innerHTML=html;$('dialog').showModal();$('dialog').scrollTop=0}
function csv(name,rows){
 const cell=x=>{let s=x==null?'':String(x);if(typeof x==='string'&&/^[=+@-]/.test(x))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
 const file=new Blob(['\ufeff',rows.map(r=>r.map(cell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8;'});
 const a=document.createElement('a');a.href=URL.createObjectURL(file);a.download=name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
async function api(path,q){const r=await fetch('/v2/'+path+'?'+new URLSearchParams(q));if(!r.ok)throw Error(r.status);return r.json()}
const yearOpts=[['all','全部年份'],...D.folds.map(x=>[x.year,x.year+' 年'])];
function dateBar(key,v){
 const i=days.indexOf(v);
 return `<div class="dateCtrl"><label>信号日</label><button class="square" aria-label="上一个交易日" id="${key}Prev" ${i===0||!live?'disabled':''}>‹</button>${select(key+'Date',live?[...days].reverse():[last.d],v,'信号日')}<button class="square" id="${key}Next" aria-label="下一个交易日" ${i===days.length-1||!live?'disabled':''}>›</button>${btn(key+'Last','最新')}</div>`
}
function dateEvents(key,go){const sel=$(key+'Date');sel.onchange=()=>go(sel.value);$(key+'Prev').onclick=()=>go(days[days.indexOf(sel.value)-1]);$(key+'Next').onclick=()=>go(days[days.indexOf(sel.value)+1]);$(key+'Last').onclick=()=>go(last.d)}
let plots=new Map();
function plot(id,dates,lanes,height=255){
 function draw(){
 const box=$(id);if(!box||!box.clientWidth||!dates.length)return;
 const w=box.clientWidth,h=height,left=w<420?45:52,right=12,top=9,bottom=24,gap=18,N=dates.length;
 const area=w-left-right,X=i=>left+area*i/Math.max(1,N-1),space=h-top-bottom-gap*(lanes.length-1);
 let out='',cursor=top,lines=[];
 for(const [li,lane] of lanes.entries()){
   const ph=space*(lane.ratio||1),allv=lane.lines.flatMap(s=>s.y).filter(x=>x!=null);
   if(lane.base!=null)allv.push(lane.base);
   const lo=Math.min(...allv),hi=Math.max(...allv),pad=(hi-lo||Math.abs(hi)*.05||.02)*.09;
   const low=lo-pad,high=hi+pad,org=cursor,bot=org+ph,Y=y=>bot-(y-low)*ph/(high-low);
   const ticks=lane.ticks||4;
   for(let k=0;k<=ticks;k++){
    const v=low+(high-low)*k/ticks,y=Y(v);
    out+=`<line x1="${left}" y1="${y}" x2="${w-right}" y2="${y}" stroke="#e3ebed" stroke-dasharray="3 3"/><text x="${left-8}" y="${y+4}" text-anchor="end">${lane.label(v)}</text>`
   }
   if(lane.base!=null)out+=`<path d="M${left} ${Y(lane.base)}H${w-right}" stroke="#93a8ad" stroke-dasharray="5 4"/>`;
   lane.lines.forEach((s,j)=>{
    let path='',previous=false;
    s.y.forEach((v,k)=>{if(v==null){previous=false;return}path+=(previous?'L':'M')+X(k).toFixed(2)+' '+Y(v).toFixed(2);previous=true});
    const uid='fill'+id+li+j;
    if(s.fill&&N>1)out+=`<defs><linearGradient id="${uid}" x2="0" y2="1"><stop stop-color="${s.c}" stop-opacity=".16"/><stop offset="1" stop-color="${s.c}" stop-opacity=".01"/></linearGradient></defs><path d="${path}L${X(N-1)} ${bot}L${left} ${bot}Z" fill="url(#${uid})"/>`;
    out+=`<path d="${path}" fill="none" stroke="${s.c}" stroke-width="${N>400?1.35:1.9}" stroke-linejoin="round" stroke-linecap="round"/>`;
    if(s.y.at(-1)!=null)out+=`<circle cx="${X(N-1)}" cy="${Y(s.y.at(-1))}" r="3.5" stroke="white" stroke-width="1.5" fill="${s.c}"/>`;
    lines.push({...s,Y});
   });cursor=bot+gap;
 }
 const ticks=Math.min(N,Math.max(2,Math.floor(area/95)+1));
 const longSpan=Date.parse(dates.at(-1))-Date.parse(dates[0])>210*86400000;
 for(let k=0;k<ticks;k++){
  const i=Math.round(k*(N-1)/Math.max(1,ticks-1));
  out+=`<text x="${X(i)}" y="${h-3}" text-anchor="${k===0?'start':k===ticks-1?'end':'middle'}">${dates[i].slice(longSpan?0:5,longSpan?7:10).replace('-','.')}</text>`;
 }
 box.innerHTML=`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(lines.map(s=>s.name).join('、'))}走势">${out}<g class="cursor"></g></svg>`;
 const hover=box.querySelector('.cursor');
 box.onpointermove=e=>{
   const i=Math.min(N-1,Math.max(0,Math.round((e.clientX-box.getBoundingClientRect().left-left)/area*(N-1))));
   hover.innerHTML=`<path d="M${X(i)} 0V${h-bottom}" stroke="#8da0a3" stroke-dasharray="3 3"/>`+lines.map(s=>s.y[i]==null?'':`<circle cx="${X(i)}" cy="${s.Y(s.y[i])}" r="3.7" fill="${s.c}" stroke="white"/>`).join('');
   tip(e,`<b>${esc(dates[i])}</b>`+lines.map(s=>`<div class="pair">${s.name}<b>${s.format(s.y[i])}</b></div>`).join(''))
 };
 box.onpointerleave=()=>{hover.innerHTML='';untip()};
 }
 plots.set(id,draw);draw()
}
function guide(){
 modal('研究方法与数据边界',`<h3>两类模型，三个预测目标</h3><p>沪深 300 模型每个交易日只有一条记录，用 5 个市场因子拟合带正则项的逻辑回归。个股模型将其余 20 个因子转换为当天的市场分位，分别训练两套 LightGBM，判断个股复权收盘价是否上涨、收益是否高于同期可评价股票的中位数。两者都不输入大盘概率。</p>
 <h3>时间边界</h3><p>每年重训。个股训练截至测试年的前两年，用前一年单独校准。大盘模型使用测试年前已到期的全部信号。跨越训练和验证边界的 5 日标签均剔除。每条信号在收盘后产生，以第 5 个市场交易日收盘评价。持平归为未涨，缺价和未到期的记录不计分。</p>
 ${table(['测试年','个股训练标签截至','校准标签截至','大盘训练日数','个股测试条数'],D.folds.map(f=>tr([f.year,f.trainEnd,f.calEnd,int(f.marketN),int(f.te)])).join(''))}
 <h3>历史行情</h3><p>使用本地缓存的腾讯日线与 MoneyTree 证券清单。按交易日当时可得行情选股，代码、名称和行业仅供查询，名称及行业来自当前快照。历史停牌、退市、企业行动及未覆盖证券会影响结果。最后 5 个信号日尚无完整的 5 日结果。</p><p>模拟仅供研究。策略页面列有执行规则，回测没有连接任何券商。${live?'':'离线文件只保存最新一期完整排行和四组默认回测。历史查询、重算参数和逐笔下载需双击“启动研究台V2.cmd”。'}</p>`)
}
function start(){
 all('[data-icon]').forEach(a=>a.innerHTML=svg(icons[a.dataset.icon]));
 $('latest').textContent=last.d;$('connection').textContent=live?'本地研究服务':'离线快照';
 if(live)$('v1').href='/v1#factors';else $('v1').href='index.html#factors';
 $('close').onclick=()=>$('dialog').close();$('dialog').onclose=()=>{plots.delete('stockPlot');untip();document.body.append($('tip'))};
 $('help').onclick=$('guide').onclick=guide;
 function go(){
  let name=location.hash.slice(1);if(!['market','rank','factor','backtest'].includes(name))name='market';
  $('dialog').close();untip();plots.clear();
  all('nav a').forEach(a=>{const on=a.hash==='#'+name;a.classList.toggle('on',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
  all('main section').forEach(a=>a.hidden=a.id!==name);
  ({market:marketView,rank:rankView,factor:factorView,backtest:backtestView})[name]();
  document.title=document.querySelector('nav a.on').textContent+' · A 股研究台';window.scrollTo(0,0)
 }
 let resize;window.addEventListener('resize',()=>{clearTimeout(resize);resize=setTimeout(()=>{for(const p of plots.values())p()},100)});
 window.addEventListener('hashchange',go);go()
}
