const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
 const errors=[];
 try{
 const p=await browser.newPage({viewport:{width:1440,height:955},acceptDownloads:true});
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+" "+r.url())});
 p.setDefaultTimeout(9000);
 const url=process.argv[2]||'http://127.0.0.1:8778/';
 async function dl(sel){
   const [file]=await Promise.all([p.waitForEvent('download'),p.click(sel)]);
   const n=fs.readFileSync(await file.path(),'utf-8').split('\n').length-1;
   console.log(sel,n);assert(n>0);
 }
 const nav=async k=>{await p.click('nav a[href="#'+k+'"]');await p.waitForSelector('#'+k+':not([hidden]) .card')};
 const snap=n=>p.screenshot({path:'reports/v3-'+n+'.png'});
 await p.goto(url);await p.waitForSelector('#navPlot svg');
 await snap('overview');await dl('#exportNav');
 await p.click('#chartMode [data-key="dd"]');assert.match(await p.innerText('#overview .kpis'),/25.61%/);
 await p.selectOption('#nset','50');await p.selectOption('#vset','buffer');
 assert.match(await p.innerText('#overview .kpis'),/59.50%/);
 await p.selectOption('#nset','20');assert.match(await p.innerText('#overview .kpis'),/46.52%/);
 await p.click('#steps [data-case=full]');await p.click('#edit');
 await p.waitForSelector('#run3');await snap('lab');
 await p.selectOption('#stopFilter','block');assert(await p.locator('#traces tbody tr').count()>0);
 await dl('#exportStops');await dl('#allOrders');
 await p.click('#traceView [data-key=hold]');await p.click('#traceView [data-key=log]');
 for(const key of ['stop','risk','finance','buffer'])await p.uncheck('#switch_'+key);
 await p.click('#run3');
 await p.waitForFunction(()=>document.querySelector('#runNote').textContent.includes('已完成'));
 assert.match(await p.innerText('#result3'),/87.77%/);assert.match(await p.innerText('#result3'),/6.14%/);
 await p.check('#switch_buffer');await p.check('#switch_stop');await p.check('#switch_finance');
 await p.fill('#p_finance','18');await p.fill('#p_hard','6');await p.selectOption('#p_size','50');
 await p.selectOption('#p_start','2025-02-05');await p.selectOption('#p_end','2025-05-06');
 await p.click('#run3');await p.waitForFunction(()=>document.querySelector('#runNote').textContent.includes('已完成'));
 await nav('overview');assert.match(await p.innerText('#overview .intro'),/2025-02-05/);
 await nav('finance');await p.waitForSelector('#finTable');await snap('finance');await dl('#saveRanks');
 await p.selectOption('#finDate','2023-03-03');await p.waitForSelector('#finTable button');
 await p.selectOption('#avail3','no');assert(await p.locator('#finTable tbody button').count()>0);
 await p.selectOption('#avail3','all');await p.fill('#q3','600036');await p.click('#finTable button');
 assert.match(await p.innerText('#dialogTitle'),/招商银行/);assert.match(await p.innerText('#dialogBody'),/2023-03-03/);
 await p.click('#close');await p.selectOption('#weight3','0');await p.waitForSelector('#finTable button');assert.match(await p.innerText('#finTable'),/不变/);
 await nav('validation');await p.waitForSelector('#phaseRows');await snap('validation');
 await p.click('#phaseN [data-key="20"]');await p.click('#phaseView [data-key="dd"]');await dl('#verifyCsv');
 await p.click('#stressRows [data-case=noStop] button');await p.waitForSelector('#navPlot svg');assert.match(await p.innerText('#overview .kpis'),/9.85%/);
 await p.click('#guide');await p.waitForSelector('dialog[open]');await p.keyboard.press('Escape');
 await p.goto(url+'v2.html#rank');await p.waitForSelector('#rTable button');
 await p.goto(url+'?strategy=buffer&n=50#overview');await p.waitForSelector('#navPlot svg');
 assert.match(await p.innerText('#overview .kpis'),/59.50%/);
 await p.goto(pathToFileURL(path.resolve('v3.html')).href);
 for(const w of [1024,768,390]){
   await p.setViewportSize({width:w,height:850});
   for(const k of ['overview','lab','finance','validation']){
    await nav(k);await p.waitForTimeout(145);
    const size=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
    assert(size[0]<=size[1]+1,k+' '+size);
    if(w===390)await snap('mobile-'+k);
    if(k==='lab')assert(await p.isDisabled('#run3'));
   }
 }
 assert.deepEqual(errors,[]);console.log('V3 浏览器检查通过')
 }finally{console.log('页面错误',errors);await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
