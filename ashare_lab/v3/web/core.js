const data3=D.comp, sizes3=[10,20,50,100], groups3=['base','buffer','dynamic','stopped','full'];
const names3={base:'复现第二版',buffer:'仅降低换手',dynamic:'低换手 + 动态仓位',stopped:'低换手 + 动态 + 止损',full:'第三版完整规则'};
const session={pair:D.presets[20],name:'第三版完整规则',preset:'full',chart:'net',view:'stop',fDate:last.d,fWeight:20};
const firm=s=>D.stocks[s], feeText=x=>fmt(x/10000,2)+' 万', gain=x=>x>0?'deltaUp':x<0?'deltaDown':'';
const posText=x=>x==null?'—':x>0?'上升 '+int(x):x<0?'下降 '+int(-x):'不变';
const withSign=(x,d=2)=>x==null?'—':(x>0?'+':'')+fmt(x,d);
const tagDiff=(x,rev=false)=>`<span class="${gain(rev?-x:x)}">${diff(x)}</span>`;
const pairs=(a,b,c)=>`<div class="metricPair"><span>${a}</span><span>${b}</span><b>${c}</b></div>`;
const moneyUnit=x=>x==null?'—':Number(x).toLocaleString('zh-CN',{maximumFractionDigits:2,minimumFractionDigits:2});
function explanation(){
 modal('第三版研究说明',`<h3>比较对象</h3><p>两版使用同一批第二版样本外跑赢概率、初始资金 100 万元、收盘后信号和下一交易日开盘模拟。第二版按前 N 只等权调仓。第三版保留第二版的预测模型，对排名、持仓和退出规则作调整。使用相同费率、滑点、调仓日期与估值日期，均不启用第二版大盘概率开关。</p>
 <h3>降低换手</h3><p>默认保留综合排名前 5N 以内的原持仓。跌出保留范围后，每个调仓日最多主动替换目标数量的 25%，向下取整且至少一只。止损、退市和失去信号的退出不计入这个上限。已有持仓偏离目标不超过目标金额的 20% 时跳过小额调整。</p>
 <h3>动态管理</h3><p>沪深 300 的 20 日年化波动率用于计算总仓位。用目标波动率除以已实现波动率，限制在 50% 至 100% 之间。收盘低于 60 日均线时再乘以弱市系数。股间按波动率倒数分配，每只股票最多占目标等权额度的 1.5 倍。调仓日以外仅执行止损或重试受阻卖单。</p>
 <h3>止损与冷静期</h3><p>每日收盘以复权价检查含买入成本的平均持仓成本和持仓以来最高收盘价。两项都触发时归为成本止损。下一交易日开盘卖出，开盘跌停或停牌时继续持有并逐日重试。实际成交后，在冷静期内不再买入。阈值无法保证实际亏损上限。</p>
 <h3>财务排名</h3><p>以公告、入库和最后更新日期的最大值为信息截止日，下一交易日才可使用。财报期末距信号日超过 550 个自然日或少于 3 项有效指标时，保留第二版原名次。可用股票按原排名分位与 6 项财务分位均值加权，在原有可用名次间重新排列。财务分是相对分数，不能当成上涨概率。</p>
 <h3>执行与风险边界</h3><p>沿用第二版开盘限价代理规则和整手限制。缺价延续上次估值，确认退市且无报价时核销。成交价和配股数按开盘价估算。无融资，期末不强制平仓。默认单边费率 3 基点、滑点 5 基点，卖出额外 5 基点。未计排队、容量、最低佣金、分红税和利息。年化 242 个交易日，夏普的无风险利率为零。</p>
 <p>数据来自本地腾讯行情与 MoneyTree 清单、东方财富业绩报表快照。财务源缺少已退市股票的完整历史版本，历史截面存在选择偏差。结果用于比较历史规则，不能视为独立前瞻验证。${live?'':'离线文件支持预置情景，修改参数重算或查询历史财务榜单需启动本地程序。'}</p>`)
}
async function request3(action,query){const r=await fetch('/v3/'+action+'?'+new URLSearchParams(query));if(!r.ok)throw Error('请求失败');return r.json()}
function getCase(k,n){
 return k==='full'?D.presets[n].current:+n===20?D.cases[k]:D.more[n][k]
}
function useCase(k,n=20){
 session.pair={base:D.presets[n].base,current:getCase(k,n)};session.name=names3[k]||data3.book[k].title;session.preset=k;
}
function go(key){if(location.hash==='#'+key)display();else location.hash=key}
function display(){
 const key=location.hash.slice(1),active=['overview','lab','finance','validation'].includes(key)?key:'overview';
 $('dialog').close();untip();plots.clear();
 all('nav a').forEach(a=>{const on=a.hash==='#'+active;a.classList.toggle('on',on);if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
 all('main section').forEach(s=>s.hidden=s.id!==active);
 ({overview:overview,lab:lab,finance:finance,validation:validation})[active]();
 document.title=document.querySelector('nav a.on').textContent+' · A 股研究台 V3';
 window.scrollTo(0,0)
}
function initV3(){
 const query=new URLSearchParams(location.search);
 const variant=query.get('strategy'),n=Number(query.get('n')||20);
 if(sizes3.includes(n)&&Object.keys(data3.book).includes(variant))useCase(variant,n);
 all('[data-icon]').forEach(i=>i.innerHTML=svg(icons[i.dataset.icon]));
 $('service').textContent=live?'本地研究服务':'离线快照';
 $('snapshot').textContent=last.d;
 $('close').onclick=()=>$('dialog').close();
 $('help').onclick=$('guide').onclick=explanation;
 let timer3;window.addEventListener('resize',()=>{clearTimeout(timer3);timer3=setTimeout(()=>{for(const f of plots.values())f()},120)});
 window.addEventListener('hashchange',display);display()
}
