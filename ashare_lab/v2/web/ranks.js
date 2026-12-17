const rankState={};
const rankSort=[[1,'跑赢概率从高到低'],[3,'上涨概率从高到低'],[4,'5 日涨幅从高到低'],[5,'波动率从低到高'],[-1,'跑赢概率从低到高']];
function resetRanks(date){Object.assign(rankState,{date,ex:'ALL',market:'ALL',ind:'ALL',q:'',order:1,page:1})}
resetRanks(last.d);
const stock=sid=>D.stocks[sid];
function rankTable(rows,outcome=true){
 const show=outcome&&rows.some(x=>x[7]!=null);
 return table(['全市名次','<span style="display:block;text-align:left">证券 / 代码</span>','跑赢概率','上涨概率','收盘价','近 5 日涨幅','20 日波动率','板块','行业',...(show?['后 5 日实际']:[])],
 rows.map(([s,pos,beat,up,mom,risk,px,fwd])=>{
   const [,code,name,,board,industry]=stock(s);
   return tr([`<span class="num ${pos<=3?'top':''}">${int(pos)}</span>`,
   `<div class="left"><button data-stock="${s}">${esc(name)}</button><small>${esc(code)}</small></div>`,
   `<div class="prob"><div class="rail"><i style="width:${beat*100}%"></i></div><b>${pct(beat)}</b></div>`,
   pct(up),fmt(px),signed(mom),pct(risk),esc(board),esc(industry),...(show?[signed(fwd)]:[])],`class="clickrow" data-sid="${s}"`)
 }).join(''))
}
function bindStocks(el,rows,date){el.onclick=e=>{const tr=e.target.closest('tr[data-sid]');if(!tr)return;
 showStock(rows.find(r=>r[0]===Number(tr.dataset.sid)),date)}}
function showStock(row,date){
 const [s,k,b,u,mom,v,px,ret]=row;
 const [,code,name,ex,board,ind]=stock(s);
 const ref=daily[days.indexOf(date)];
 modal(name+'　'+code,`<div class="row spaced">${tag(date+' 收盘')+tag(esc(board)+' · '+esc(ind))+tag('全市第 '+int(k)+' 名','green')}</div>`+
 stats([['跑赢中位数概率',pct(b)],['自身上涨概率',pct(u)],['沪深 300 上涨概率',pct(ref.p)],['收盘价',fmt(px)]])+
 `<div class="tint">近 5 日涨幅 ${signed(mom)}　·　20 日波动率 ${pct(v)}　·　后 5 日实际收益 ${ret==null?'尚无结果':signed(ret)}</div><div id="sHistory" class="spaced">${live?'正在读取股价信号…':'离线版可查最新一期信号。启动本地研究台可查询 60 期历史与因子值。'}</div>`);
 if(!live)return;
 $('dialog').append($('tip'));
 const host=$('sHistory');
 api('history',{sid:s,date}).then(a=>{
  if(host!==$('sHistory'))return;
  host.innerHTML=`<h3>最近 ${a.series.length} 期个股信号</h3>${legend([['跑赢概率',C.green],['上涨概率',C.blue]])}<div id="stockPlot" class="plot"></div><p class="note">时间轴仅含截至所选日可用的个股信号。大盘概率单独预测，不参与个股排序。</p>
  <h3>个股因子原值</h3><div class="inlineData">${D.stockFields.map(k=>`<div title="${esc(meta[k].formula)}"><small>${esc(meta[k].title)}</small>${fmt(a.values[k],5)}</div>`).join('')}</div>`;
  plot('stockPlot',a.series.map(v=>v[0]),[{base:.5,label:v=>pct(v,0),lines:[{name:'跑赢概率',c:C.green,y:a.series.map(v=>v[2]),format:v=>pct(v)},{name:'上涨概率',c:C.blue,y:a.series.map(v=>v[3]),format:v=>pct(v)}]}],185)
 }).catch(()=>host.textContent='未读到个股明细，请检查本地服务。')
}
let rankRequest=0;
async function rankView(){
 const st=rankState,token=++rankRequest;
 const choices=i=>[['ALL','全部'],...Array.from(new Set(D.stocks.map(s=>s[i]))).sort((a,b)=>a.localeCompare(b,'zh-CN'))];
 $('rank').innerHTML=head('全市场排行','按未来 5 日跑赢同期股票收益中位数的概率排名，点击证券查看预测详情。',dateBar('r',st.date))+
 `<article class="card"><div class="controls">
 <label class="wide">证券名称或代码<input id="srch" type="search" placeholder="输入代码或名称" value="${esc(st.q)}"></label>
 ${control('rEx','交易所',[['ALL','全部市场'],['SH','上交所'],['SZ','深交所'],['BJ','北交所']],st.ex)}
 ${control('rBoard','板块',choices(4),st.market)}
 ${control('rInd','行业',choices(5),st.ind)}
 ${control('rSort','排序方式',rankSort,st.order,'wide')}
 ${btn('rExport','导出榜单 ↓')}</div>
 <hr class="divider"><div class="pair"><h2 id="rCount">正在加载…</h2><span class="mini" id="rHint"></span></div>
 <div id="rTable"></div><div id="rPager" class="pg"></div>
 <p class="note">筛选仅改变展示范围，全市名次始终按当日跑赢概率排序。并列按原始得分和证券代码排序。历史名称、板块和行业来自当前快照，仅供查询。缺少完整近期行情的证券未参与排名。${live?'':'离线版只含最新一期，历史排行需启动本地服务。'}</p></article>`;
 dateEvents('r',date=>{st.date=date;st.page=1;rankView()});
 const exportBtn=$('rExport');exportBtn.disabled=true;
 let records;
 try{records=await loadDay(st.date)}catch{if(token===rankRequest)$('rCount').textContent='榜单加载失败，请检查本地服务或切换日期';return}
 if(token!==rankRequest)return;
 const pageSize=30;
 function display(){
  const query=st.q.toLowerCase().replace(/\s/g,'');
  const filt=records.filter(r=>{
   const [,c,n,ex,b,i]=stock(r[0]);return (st.ex==='ALL'||ex===st.ex)&&(st.market==='ALL'||b===st.market)&&(st.ind==='ALL'||i===st.ind)&&(!query||(c+n).toLowerCase().replace(/\s/g,'').includes(query))
  });
  if(st.order===-1)filt.reverse();else if(st.order!==1)filt.sort((a,b)=>(st.order===5?a[5]-b[5]:b[st.order]-a[st.order])||a[1]-b[1]);
  const n=Math.max(1,Math.ceil(filt.length/pageSize));st.page=Math.max(1,Math.min(n,st.page));
  $('rCount').innerHTML=`${int(filt.length)} 只股票 <small>当日覆盖 ${int(records.length)} 只</small>`;
  $('rHint').textContent=st.date+'　·　大盘上涨概率 '+pct(daily[days.indexOf(st.date)].p);
  $('rTable').innerHTML=rankTable(filt.slice((st.page-1)*pageSize,st.page*pageSize));
  bindStocks($('rTable'),records,st.date);
  $('rPager').innerHTML=btn('first','首页')+btn('prev','上一页')+`<input id="pageJump" aria-label="页码" min="1" max="${n}" type="number" value="${st.page}"><span>/ ${n} 页</span>`+btn('next','下一页')+btn('endPage','末页');
  $('first').disabled=$('prev').disabled=st.page===1;$('next').disabled=$('endPage').disabled=st.page===n;
  function jump(k){st.page=k;display();$('rCount').scrollIntoView({block:'start'})}
  $('first').onclick=()=>jump(1);$('prev').onclick=()=>jump(st.page-1);$('next').onclick=()=>jump(st.page+1);$('endPage').onclick=()=>jump(n);$('pageJump').onchange=e=>jump(parseInt(e.target.value)||1);
  exportBtn.disabled=!filt.length;
  exportBtn.onclick=()=>csv('全市场排行-'+st.date,[['日期','名次','代码','公司快照','交易所','板块快照','行业快照','收盘价','5日跑赢概率','5日上涨概率','过去5日涨幅','20日波动率','后5日实际收益','后5日实际跑赢'],...filt.map(([s,pos,b,u,m,v,px,f,h])=>[st.date,pos,...stock(s).slice(1),px,b,u,m,v,f,h])])
 }
 for(const [id,key] of [['srch','q'],['rEx','ex'],['rBoard','market'],['rInd','ind'],['rSort','order']]){
  $(id).oninput=e=>{st[key]=key==='order'?Number(e.target.value):e.target.value;st.page=1;display()};
  if(id!=='srch')$(id).onchange=$(id).oninput
 }
 display()
}
