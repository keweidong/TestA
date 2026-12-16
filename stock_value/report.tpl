<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>自选股研究 · 每股价值</title>
<style>
:root{--paper:#f2f5f5;--text:#162e36;--teal:#00776a;--line:#dce5e5;--muted:#5d7379;--accent:#9ef1d4;--navy:#113942}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--text);font:14px/1.65 "Microsoft YaHei UI","PingFang SC",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1180px;margin:auto;padding:22px 32px 46px}
h1,h2,h3,p{margin:0}h1{font-size:21px;letter-spacing:.5px}h2{font-size:18px}h3{font-size:15px}
a{color:var(--teal);text-decoration:none}a:hover{text-decoration:underline}
small,.muted{font-size:12px;color:var(--muted)}.num,b,strong{font-family:"Segoe UI",system-ui,"Microsoft YaHei",sans-serif}
button,select,input{font:inherit;color:inherit;cursor:pointer;accent-color:var(--teal)}
button,select{background:white;padding:6px 12px;border:1px solid var(--line);border-radius:8px}button:hover{border-color:var(--teal);color:var(--teal)}
:focus-visible{outline:3px solid #db9a3b;outline-offset:2px}
.row,.between,.identity,.stamp,.switch,.buttons{display:flex;align-items:center;gap:12px}.between{justify-content:space-between}
.logo{background:var(--navy);border-radius:10px;width:36px;height:36px;padding:6px;color:var(--accent)}
.stamp{font-size:12px;color:var(--muted)}.switch{padding:18px 0;overflow:auto;gap:10px}
.stock{padding:10px 18px;display:flex;align-items:center;justify-content:space-between;gap:28px;flex-shrink:0;border-radius:10px;text-align:left;line-height:1.4}
.stock[aria-pressed=true]{border-color:var(--teal);box-shadow:inset 0 0 0 1px var(--teal);background:#f5fffc}
.stock b{font-size:16px}.stock small{display:block}.stock .end{text-align:right}
.up{color:#bd4940}.down{color:#087660}.grid{display:grid;gap:16px;grid-template-columns:1.23fr 1fr}
.panel{border-radius:16px;background:#fff;border:1px solid var(--line);padding:22px 24px;min-width:0}
.hero{color:white;background:var(--navy);border-color:var(--navy);display:flex;flex-direction:column}
.hero small,.hero .muted{color:#bbd4d6}.hero h2{font-size:22px}.hero .between{gap:4px;flex-wrap:wrap}
.hero .model{font-size:12px;border:1px solid #487178;border-radius:6px;padding:3px 10px;color:#c9efe7}
.values{display:grid;grid-template-columns:1fr 1fr .84fr;gap:10px;margin:19px 0}
.values b{display:block;font-weight:600;font-size:clamp(22px,2.6vw,35px);line-height:1.4;letter-spacing:-.4px}
.values b.primary{color:var(--accent)}.values div:last-child b{font-size:clamp(20px,2.3vw,31px);padding-top:3px}
.axis{position:relative;height:60px;margin:0 9px 2px}
.track,.band{height:6px;position:absolute;top:28px;left:0;right:0;background:#416169;border-radius:5px}
.band{background:#7cceb9}.marker{position:absolute;top:22px;width:2px;height:18px;background:white}
.marker:before{content:"";position:absolute;top:4px;left:-4px;height:10px;width:10px;background:white;border-radius:50%}
.marker.mid,.marker.mid:before{background:var(--accent)}
.marker span{position:absolute;bottom:19px;white-space:nowrap;left:50%;transform:translateX(-50%);font-size:12px;color:#fff}
.marker.mid span{top:19px;bottom:auto;color:var(--accent)}
.caption{display:flex;justify-content:space-between;align-items:center;font-size:12px;gap:8px;line-height:1.4}
.hero .foot{margin-top:auto;border-top:1px solid #3b5c61;padding-top:11px;color:#e1eeeb;font-size:13px}
.hero .foot b{color:var(--accent)}.hero .foot p+p{margin-top:3px}
.hist{display:flex;flex-direction:column;justify-content:space-between}.hist .big{font-size:26px;font-weight:600}
.chart{width:100%;height:123px;display:block;overflow:visible}
.chart text{font:12px "Segoe UI",sans-serif;fill:var(--muted)}
.scale{display:flex;justify-content:space-between;padding-top:11px;border-top:1px solid var(--line);gap:6px}
.scale b{font-size:17px;display:block}.scale div:last-child{text-align:right}
.chartTitle{padding:5px 0 0;line-height:1.3;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}
.note{background:#fff5dd;color:#795114;border:1px solid #efdcae;border-radius:10px;padding:10px 16px;margin:12px 0 0;font-size:13px;overflow-wrap:anywhere}
.digest{display:grid;grid-template-columns:1fr 1fr;gap:24px;margin-top:14px;padding:16px 22px}
.digest div+div{border-left:1px solid var(--line);padding-left:24px}
.digest p{font-size:13px;margin-top:3px}.digest h3{color:var(--teal);font-size:13px}.digest a{color:inherit}
nav{display:flex;gap:24px;overflow:auto;margin:14px 0;border-bottom:1px solid #cbd8d8}
nav button{background:none;border:none;border-radius:0;padding:11px 1px;white-space:nowrap;font-size:15px;font-weight:600;border-bottom:3px solid transparent;color:var(--muted)}
nav button[aria-pressed=true]{color:var(--teal);border-color:var(--teal)}
table{border-collapse:collapse;white-space:nowrap;width:100%;font-size:13px}
th,td{text-align:right;border-bottom:1px solid #e8eeee;padding:10px 9px}th:first-child,td:first-child{text-align:left}th{font-weight:400;color:var(--muted);font-size:12px}
tr:last-child td{border-bottom:none}.base{background:#e9f8f2;color:#006c5a;font-weight:600}.scroll{overflow:auto;padding:6px 0}
.desc{font-size:13px;color:#53696f;margin-top:10px;line-height:1.8}.desc+.desc{margin-top:6px}
.sim label{display:grid;grid-template-columns:113px minmax(56px,1fr) 66px;gap:10px;align-items:center;margin:13px 0;font-size:13px}
.sim input{margin:0;width:100%}.sim output{font-weight:600;text-align:right}
.sim .result{background:#edf8f4;padding:12px 16px;border-radius:10px;margin-top:14px}
.result b{font-size:25px;color:#006253;display:block}
.smallBtn{font-size:12px;padding:4px 10px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:12px 0}
.toolbar button{font-size:13px;padding:4px 10px}
.toolbar button[aria-pressed=true]{border-color:var(--teal);color:var(--teal);background:#ebfaf6}
.sources{display:grid;gap:8px;grid-template-columns:repeat(4,1fr);margin:14px 0}.sources a{border-bottom:1px solid var(--line);padding:7px 0}
.list a{display:flex;gap:18px;color:var(--text);padding:10px 0;border-bottom:1px solid var(--line)}.list time{flex-shrink:0;font-size:13px;color:var(--muted)}
footer{color:var(--muted);font-size:12px;margin:16px 0;line-height:1.85}
@media(max-width:930px){main{padding:18px}.grid{grid-template-columns:1fr}.hero{min-height:320px}.values b{font-size:32px}.panel{padding:18px 20px}.values div:last-child b{font-size:28px}.stamp{gap:6px}.hist .chart{height:148px}}
@media(max-width:620px){main{padding:13px 12px}.stamp{font-size:11px;text-align:right}.stamp button,.wide{display:none}
h1{font-size:16px}h2{font-size:16px}.logo{width:28px;height:28px}.identity{gap:7px}.switch{gap:7px;padding:13px 0}
.stock{padding:9px 10px;gap:14px;font-size:12px}.stock b{font-size:13px}.stock small{font-size:11px}
.panel{padding:16px}.hero h2{font-size:19px}.values{gap:4px;grid-template-columns:1fr 1fr .85fr}
.values b,.values div:last-child b{font-size:clamp(18px,5.5vw,26px);padding:0}.values small{font-size:11px}
.digest{display:block}.digest div+div{border:none;border-top:1px solid var(--line);padding:10px 0 0;margin-top:10px}
.sources{grid-template-columns:1fr 1fr}.hero{min-height:300px}.hist .chart{height:115px}
nav{gap:16px}nav button{font-size:13px}.list a{display:block}.list time{display:block}.sim label{grid-template-columns:94px 1fr 57px;font-size:12px;gap:6px}.scale b{font-size:15px}.scale small{font-size:11px}.caption{font-size:11px}}
.pulse{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:12px}
.pulse div{border-left:2px solid #c9dcda;padding-left:13px}
.pulse b{font-size:19px;display:block}.pulse small{display:block}
.pulse div:first-child{border-color:var(--teal)}
.compact{display:none}
@media(max-width:620px){
.pulse{grid-template-columns:1fr 1fr}.pulse b{font-size:16px}
.scenario table{table-layout:fixed}.scenario th,.scenario td{font-size:12px;padding:8px 2px}.scenario th{white-space:normal}
.scenario th:first-child{width:13%}.scenario th:last-child{width:24%}
.expanded{display:none}.compact{display:inline}
}
@media(max-width:365px){.scenario th,.scenario td{font-size:11px;padding:7px 0}.stamp{max-width:145px}.hero .model{padding:3px 5px}}
@media print{main{max-width:100%;padding:0}.switch,button,nav{display:none!important}body{background:white}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}.panel,tr{break-inside:avoid}.scroll{overflow:visible}td,th{padding:5px}}
</style>
</head>
<body>
<main>
<header class="between">
<div class="identity"><svg viewBox="0 0 26 26" class="logo" aria-hidden="true"><path d="M4 22V11M13 22V5M22 22V14" stroke="currentColor" stroke-width="4" stroke-linecap="round"/></svg><h1>自选股研究<span class="wide"> · 估值日报</span></h1></div>
<div class="stamp"><span id="asof"></span><button onclick="window.print()">打印本页</button></div>
</header>
<div id="failed"></div>
<div id="watch" class="switch" aria-label="切换股票"></div>
<section id="top"></section>
<nav id="nav" aria-label="查看明细"></nav>
<section id="content"></section>
<footer>金额均为人民币。情景估值取决于所设条件，三档数值不代表概率区间或未来成交价。数据可能延迟、缺漏或修订，请核对原始公告。仅供研究，不构成投资建议。<br>本页可离线查看。双击「更新自选股.cmd」获取新数据，临时查股请使用「查询其他股票.cmd」。</footer>
<noscript>浏览器需允许本地 JavaScript 才能显示交互报告。也可打开 history 下的 factors.csv。</noscript>
</main>
<script id="data" type="application/json">__PAYLOAD__</script>
<script>
"use strict";
const {stocks,failed}=JSON.parse(document.getElementById('data').textContent);
const el=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(x,n=2)=>Number.isFinite(x)?x.toLocaleString('zh-CN',{minimumFractionDigits:n,maximumFractionDigits:n}):'—';
const pc=(x,sign=false)=>Number.isFinite(x)?(sign&&x>0?'+':'')+num(x)+'%':'—';
const money=x=>Number.isFinite(x)?num(x)+' 元':'—';
const link=(url,text)=>'<a rel="noopener noreferrer" target="_blank" href="'+esc(url)+'">'+esc(text)+' ↗</a>';
const btn=(text,act,active,cls='')=>'<button class="'+cls+'" aria-pressed="'+String(active)+'" onclick="'+act+'">'+text+'</button>';
const caseNames=['保守','基准','乐观'];
let selected=0,tab=0,group=0,feed=0;
function histChart(hist){
  const vals=hist.trend.map(r=>r[1]),max=Math.max(...vals),min=Math.min(...vals);
  const x=i=>48+i/(vals.length-1)*382,y=v=>9+84*(max-v)/(max-min||1);
  const pts=vals.map((v,i)=>numBare(x(i))+','+numBare(y(v))).join(' ');
  function numBare(n){return n.toFixed(2)}
  const ticks=[max,(max+min)/2,min].map(v=>`<path d="M48 ${y(v)}H430" stroke="#dfebea" stroke-dasharray="3 3"/><text x="1" y="${y(v)+4}">${num(v)}</text>`).join('');
  return `<svg class="chart" viewBox="0 0 440 119" role="img" aria-label="历史估值倍数，最近值 ${num(hist.now)}">
  <defs><linearGradient id="shade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#008675" stop-opacity=".17"/><stop offset="100%" stop-color="#008675" stop-opacity="0"/></linearGradient></defs>
  ${ticks}<polygon points="48,94 ${pts} 430,94" fill="url(#shade)"/><polyline points="${pts}" fill="none" stroke="#007e6e" stroke-width="1.7" stroke-linejoin="round"/>
  <circle cx="430" cy="${y(vals.at(-1))}" r="3.7" fill="#007e6e"/>
  ${[0,.5,1].map((v,i)=>`<text x="${48+v*382}" y="113" text-anchor="${['start','middle','end'][i]}">${esc(hist.trend[Math.round((vals.length-1)*v)][0].slice(0,7))}</text>`).join('')}</svg>`;
}
function historical(h){
 if(!h)return '<section class="panel hist"><h2>历史估值对照</h2><p class="desc">缺少足够的有效倍数或每股数据，暂不折算。</p></section>';
 return `<section class="panel hist"><div class="between"><h2>历史估值对照</h2><small>近 5 年内 · ${h.n} 个有效交易日</small></div>
 <div class="chartTitle"><span class="big num">${num(h.now)}×</span><span>${h.metric}　历史分位 <b>${num(h.rank,1)}%</b></span></div>
 ${histChart(h)}<div class="scale">${h.levels.map((v,i)=>`<div><small>${['下四分位','中位数','上四分位'][i]} · ${num(h.multiples[i])}×</small><b>${num(v)}</b></div>`).join('')}</div>
 <small>按当前每股数据折算，仅用于对照过往定价。</small></section>`;
}
function gauge(c,price){
 const [lo,mid,hi]=c.map(z=>z.value);
 const min=Math.min(lo,price),max=Math.max(hi,price);
 const pos=x=>max===min?50:9+82*(x-min)/(max-min);
 return `<div class="caption"><span>保守　<b>${num(lo)}</b></span><span>乐观　<b>${num(hi)}</b></span></div>
 <div class="axis"><div class="track"></div><div class="band" style="left:${pos(lo)}%;right:${100-pos(hi)}%"></div>
 <div class="marker" style="left:${pos(price)}%"><span>收盘</span></div>
 <div class="marker mid" style="left:${pos(mid)}%"><span>基准</span></div></div>`;
}
function hero(s){
 const i=s.info,m=s.model,b=i.bank,r=m?.cases[1],c=m?.cases;
 const method=b?'银行 · 合理市净率':'两阶段股利折现';
 const reverse=b?'可持续 ROE':'未来 5 年 EPS 年增速';
 const foot=m?`<p>保持其余基准假设不变，收盘价对应的${reverse}为 <b>${pc(m.implied)}</b>，基准假设为 <b>${pc(r.driver)}</b>。</p>`:'<p>本次未给出情景估值。请查看数据提示及历史倍数是否可用。</p>';
 return `<section class="panel hero">
 <div class="between"><div><h2>${esc(s.name)} <small>${esc(s.code)}</small></h2><small>${s.trade} 收盘 · ${esc(s.industry)} · 元 / 股</small></div><span class="model">${m?method:"情景估值暂停"}</span></div>
 <div class="values"><div><small>收盘价</small><b>${num(i.price)}</b></div><div><small>基准估值</small><b class="primary">${num(r?.value)}</b></div><div><small>基准较收盘</small><b>${pc(m?.gap,true)}</b></div></div>
 ${m?gauge(c,i.price):''}<div class="foot">${foot}</div></section>`;
}
function digest(s){
 const {info:i,summary:q,model:m,relative:h}=s,r=m?.cases[1];
 let context=i.bank?`净息差 ${pc(q.NET_INTEREST_MARGIN)}，不良率 ${pc(q.NONPERLOAN)}。`:`毛利率 ${pc(q.XSMLL)}。`;
 const financial=`截至 ${i.period}，年内营收同比 ${pc(q.TOTALOPERATEREVETZ,true)}，归母利润同比 ${pc(q.PARENTNETPROFITTZ,true)}，最近单季归母利润同比 ${pc(q.DJD_DPNP_YOY,true)}。${context}`;
 let interpretation='';
 if(m&&h){
  const gap=h.levels[1]/i.price-1;
  const dir=x=>x>0?'高于':x<0?'低于':'等于';
  interpretation=`基准估值${dir(m.gap)}收盘价，历史中位倍数折算价${dir(gap)}收盘价。`;
 }
 if(m)interpretation+=i.bank?`若可持续 ROE 下调 1 个百分点，其他条件不变，每股估值减少 ${money(i.book/(r.k-r.g))}。`:`基准估值中 ${pc(r.terminal_pct)} 来自第 5 年以后的股利，对折现率和永续增速敏感。`;
 if(!m)interpretation='盈利、派息或行业等前提不满足时暂停模型。可继续核对财报和行业走势。';
 const prior=s.prior?`<p class="muted" style="margin-top:9px">前次采集 ${s.prior.asof.slice(0,10)}　收盘 ${money(s.prior.price)}　基准 ${money(s.prior.value)}　此后公告样本 ${s.prior.new_reports} 条</p>`:'';
 return `<div class="grid">${hero(s)}${historical(h)}</div>
 ${[...s.notes,...Object.entries(s.errors).map(([k,v])=>k+' 暂不可用 · '+v)].map(n=>'<div class="note">'+esc(n)+'</div>').join('')}
 <section class="panel digest"><div><h3>最近一期经营表现</h3><p>${financial}</p></div><div><h3>如何读这两个价位</h3><p>${interpretation}</p></div></section>${prior}`;
}
function scenario(s){
 const i=s.info,b=i.bank,m=s.model,c=m?.cases,r=c?.[1],d=i.dividends;
 if(!m)return '<div class="panel">本次无可用模型。请查看上方提示、全部因子和来源。</div>';
 const title=b?'可持续 ROE':'前 5 年 EPS 增速';
 const how=b?`普通股滚动 EPS ${money(i.eps)}，除以期初、期末每股净资产均值，近四季 ROE 约 ${pc(i.roe)}。${m.fixed_roe?'三档 ROE 使用个股设置。':'三档分别保留该水平的 '+m.assumptions.roe_retained_pct.map(x=>x+'%').join('、')+'。'}`:
 `以滚动利润和当前股本折算 EPS ${money(i.eps)}。前 5 年派息率 ${pc(r.pay)}${m.fixed_pay?'（个股自设）':'，参考 '+d.fiscal+' 财年已实施分红'}。成熟期 ROE 分别为 ${c.map(z=>pc(z.mature)).join('、')}。`;
 const formula=b?`每股价值 = 净资产 ${money(i.book)} ×（可持续 ROE − 永续增速）÷（股权成本 − 永续增速）。`:
 '每股价值为前 5 年预计股利和期末价值的折现之和。成熟期派息率 = 1 − 永续增速 ÷ 成熟期 ROE。简化为每年末派息，已公告的股息不再单独加价。';
 const controls=[['driver',title,b?1:-20,b?30:40],['k','股权成本',4,22],['g','永续增速',0,7]];
 if(!b)controls.push(['pay','前 5 年派息率',1,100],['mature','成熟期 ROE',4,45]);
 return `<div class="grid">
 <section class="panel"><h2>三种情景</h2><p class="desc">${how}</p>
 <div class="scroll scenario"><table><thead><tr><th>情景</th><th><span class="expanded">${title}</span><span class="compact">${b?"ROE":"EPS 增速"}</span></th><th>股权成本</th><th>永续增速</th><th>每股价值</th></tr></thead><tbody>
 ${c.map((z,index)=>`<tr class="${index===1?'base':''}"><td>${caseNames[index]}</td><td>${pc(z.driver)}</td><td>${pc(z.k)}</td><td>${pc(z.g)}</td><td><b>${num(z.value)}</b></td></tr>`).join('')}</tbody></table></div>
 <p class="desc">${formula}</p><p class="desc">股权成本和增速是研究假设。行情、资金、新闻和机构预期供核对，均未直接加权进模型。</p>
 </section>
 <section class="panel sim"><div class="between"><h2>调整假设</h2><button class="smallBtn" onclick="showTab(0)">恢复基准</button></div>
 ${controls.map(([key,label,min,max])=>`<label><span>${label}</span><input id="s-${key}" aria-label="${label}" type="range" min="${Math.min(min,r[key])}" max="${Math.max(max,r[key])}" value="${r[key]}" step="any" oninput="simulate()"><output id="v-${key}"></output></label>`).join('')}
 <div class="result" aria-live="polite" id="result"></div>
 <p class="desc">这里的调整只影响试算结果。修改 settings.json 可保留假设。</p></section></div>`;
}
function simulate(){
 const s=stocks[selected],i=s.info;
 if(!s.model)return;
 function get(k){const x=Number(el('s-'+k).value);el('v-'+k).textContent=pc(x);return x}
 const x=get('driver'),k=get('k'),g=get('g');
 let v;
 if(i.bank){
  if(k>g&&x>g)v=i.book*(x-g)/(k-g);
 }else{
  const payout=get('pay'),roe=get('mature'),ratio=(100+x)/(100+k);
  if(k>g&&roe>g){
    v=0;
    for(let year=1;year<=5;year++)v+=i.eps*ratio**year*payout/100;
    v+=i.eps*ratio**5*(100+g)*(1-g/roe)/(k-g);
  }
 }
 el('result').innerHTML=Number.isFinite(v)?`<div class="between"><div><small>试算价值 / 股</small><b>${money(v)}</b></div><div>较收盘 ${pc((v/i.price-1)*100,true)}</div></div>`:'永续增速须低于股权成本和长期 ROE。';
}
function pulse(s){
 const row=k=>s.factors.find(z=>z[1]===k), block=(title,v,hint)=>'<div><small>'+esc(title)+'</small><b>'+esc(v)+'</b><small>'+esc(hint)+'</small></div>';
 const flow=row('5 日累计大单净额'),rate=row('个股 20 日涨跌'),margin=row('融资余额 5 日变化');
 const next=Number(s.asof.slice(0,4))+1,eps=s.forecast[next],curr=s.forecast[next-1];
 return '<div class="pulse">'+
 block('个股 20 日涨跌',pc(rate?.[2],true),s.strength==null?'缺行业可比数据':'较行业'+(s.strength>=0?'高 ':'低 ')+num(Math.abs(s.strength))+' 个百分点')+
 block('近 5 日大单及超大单',flow?.[2]==null?'—':num(flow[2])+' 亿元',flow?'截至 '+flow[4]+' · 估算净额':'暂无同口径数据')+
 block('融资余额 5 日变化',pc(margin?.[2],true),margin?'截至 '+margin[4]:'暂无同口径数据')+
 block(next+' 年机构预估 EPS',eps==null?'—':num(eps)+' 元',eps!=null&&curr>0?'较 '+(next-1)+' 年预估 '+pc((eps/curr-1)*100,true):'暂缺两年可比预测')+'</div>';
}
function factors(s){
 const groups=['全部',...new Set(s.factors.map(r=>r[0]))];
 const rows=s.factors.filter(r=>group===0||r[0]===groups[group]);
 return `<section class="panel"><div class="between"><h2>因子明细</h2><small>${esc(s.sector)} · 大盘用沪深300</small></div>
 <div class="toolbar">${groups.map((name,i)=>btn(esc(name),'group='+i+';showTab(1)',group===i)).join('')}</div>
 <p class="desc">日期为各项观测期，盈利预期采用采集日。空值以「—」表示。点击来源可核对数据。</p>
 <div class="scroll"><table><thead><tr><th>指标</th><th>数值</th><th>观测期或日期</th><th>来源</th></tr></thead><tbody>
 ${rows.map(([category,label,value,unit,when,source,digits])=>`<tr><td>${esc(label)} <small class="wide"> · ${esc(category)}</small></td><td><b>${num(value,digits)}${value===null?'':esc(unit)}</b></td><td>${esc(when)}</td><td>${link(s.sources[source],source)}</td></tr>`).join('')}</tbody></table></div></section>`;
}
function news(s){
 const labels=['公司公告','相关资讯','政策'],items=s.events[labels[feed]];
 return `<section class="panel"><h2>近期事件</h2><div class="toolbar">${labels.map((k,i)=>btn(k+' '+s.events[k].length,'feed='+i+';showTab(2)',feed===i)).join('')}</div>
 <p class="desc">${['按页面展示时间排列。公告的正式落款日可能不同。','新浪相关资讯样本可能包含行业、转载或营销内容。标题命中不代表实际影响。','中国政府网政策栏目近期文件，覆盖全国，需自行核实与个股的关联。'][feed]}</p>
 <div class="list">${items.map(([d,title,url])=>`<a target="_blank" rel="noopener noreferrer" href="${esc(url)}"><time>${esc(d)}</time>${esc(title)} ↗</a>`).join('')||'暂无可展示的记录'}</div></section>`;
}
function sources(s){
 const i=s.info;
 return `<section class="panel"><h2>来源与口径</h2>
 <p class="desc">北京时间 ${s.asof} 采集，最近收盘 ${s.trade}。${s.checked?'已核对东方财富与新浪的同日收盘价。':'仅取到单一行情源。'}财报截止 ${i.period}，公告日期 ${i.notice}。行业基准为 ${esc(s.sector)}。</p>
 <p class="desc">近四季按本期累计加上年全年再减上年同期。银行优先使用财报基本 EPS，其他公司用滚动归母利润除以当前总股本。行情 PE 可能采用不同的盈利口径。历史倍数只保留正值，分位为不高于当前值的样本占比。${s.relative?`样本从 ${s.relative.start} 至 ${s.trade}，共 ${s.relative.total} 日，其中有效 ${s.relative.n} 日，图按每五个样本抽取。`:''}</p>
 <p class="desc">个股收益连乘行情源的每日涨跌幅，指数取同期首尾点位，含分红时有口径差异。资金按东方财富大单与超大单估算。机构预期使用采集时可见的数据，积累不同日期的记录后再比较同一财年。新闻只统计列表样本与风险关键词，不能推断情绪方向。</p>
 <div class="sources">${Object.keys(s.sources).sort().map(k=>link(s.sources[k],k)).join('')}</div>
 <p class="desc">估值方法参考 ${link('https://pages.stern.nyu.edu/~adamodar/New_Home_Page/lectures/pbv.html','NYU 市净率模型')}　${link('https://pages.stern.nyu.edu/~adamodar/New_Home_Page/invfables/peratio.htm','盈利、增长与折现')}。各档参数由本地配置给定。部分链接为原始数据接口，浏览器可能显示 JSON 或有访问限制。</p></section>`;
}
function showTab(id){
 tab=id;
 const s=stocks[selected];
 el("nav").innerHTML=['估值推演','全部因子 '+s.factors.filter(r=>r[2]!==null).length,'公告与资讯','来源与口径'].map((name,n)=>btn(name,'showTab('+n+')',id===n)).join('');
 el('content').innerHTML=[scenario,factors,news,sources][tab](s);
 if(!id)simulate();
}
function choose(idx){
 selected=idx;feed=0;group=0;
 const s=stocks[idx];
 el('asof').textContent='采集于 '+s.asof.slice(0,16)+' 北京时间';
 el('watch').innerHTML=stocks.map((r,n)=>btn(`<span><b>${esc(r.name)}</b><small>${esc(r.code)}</small></span><span class="end"><b>${num(r.info.price)}</b><small class="${r.change>0?'up':'down'}">${pc(r.change,true)}</small></span>`,'choose('+n+')',idx===n,'stock')).join('');
 el('top').innerHTML=digest(s)+pulse(s);
 showTab(tab);
}
el('failed').innerHTML=Object.entries(failed).map(([k,v])=>'<div class="note">'+esc(k)+' 未更新 · '+esc(v)+'</div>').join('');
choose(0);
</script>
</body>
</html>
