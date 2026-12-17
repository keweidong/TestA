const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
 const errors=[];
 try{
 const p=await browser.newPage({viewport:{width:1440,height:968},acceptDownloads:true});
 p.setDefaultTimeout(7500);
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+" "+r.url())});
 async function download(selector){
    const [d]=await Promise.all([p.waitForEvent('download'),p.click(selector)]);
    assert.match(d.suggestedFilename(),/\.csv$/i);
    const n=fs.readFileSync(await d.path(),'utf-8').split('\n').length;
    assert(n>=2); console.log('导出',selector,n-1)
 }
 const url=process.argv[2]||'http://127.0.0.1:8777/';
 const nav=key=>p.click('nav a[href="#'+key+'"]');
 const shot=name=>p.screenshot({path:'reports/v2-'+name+'.png'});
 await p.goto(url);
 await p.waitForSelector('#marketLeaders button');
 assert.match(await p.innerText('#market'),/对照第一版/);
 await shot('market');
 await p.click('#mWindow button:last-child');await p.selectOption('#modelYear','2025');
 await p.click('#bucketMode button:last-child');
 await p.selectOption('#mDate','2024-02-01');await p.click('#openRanks');
 await p.waitForSelector('#rTable [data-sid]');
 assert.equal(await p.inputValue('#rDate'),'2024-02-01');
 assert.match(await p.innerText('#rTable thead'),/后 5 日/);
 await p.click('#rPrev');await p.waitForSelector('#rTable [data-sid]');
 assert.equal(await p.inputValue('#rDate'),'2024-01-31');
 await p.click('#rLast');await p.waitForSelector('#rTable button');
 await shot('rank');
 await p.selectOption('#rEx','BJ');
 const rows=await p.locator('#rTable tbody tr').allInnerTexts();
 assert(rows.every(r=>r.includes('.BJ')));
 await p.selectOption('#rEx','ALL');
 await p.fill('#srch','600036');await p.click('#rTable button');
 await p.waitForSelector('#stockPlot svg');assert.match(await p.innerText('#dialogTitle'),/招商银行/);
 await p.hover('#stockPlot');await p.waitForSelector('#tip');await p.click('#close');
 await p.fill('#srch','');await p.selectOption('#rSort','3');
 await p.click('#next');assert.equal(await p.inputValue('#pageJump'),'2');
 await download('#rExport');
 await nav('factor');await p.waitForSelector('#icPlot svg');await shot('factor');
 assert.equal(await p.locator('#fList tbody tr').count(),20);
 await p.click('#fMode button:nth-child(2)');
 assert.equal(await p.locator('#fChart .barRow').count(),5);
 await p.selectOption('#fSort','delta');await p.click('#fList tbody tr:first-child');
 await p.click('#fMode button:last-child');await p.waitForSelector('#fChart table');
 await p.click('#domain button:last-child');await p.selectOption('#fyear','2024');
 assert.equal(await p.locator('#fList tbody tr').count(),5);
 await p.click('#heat button[data-i="1"][data-j="2"]');
 await download('#fExport');
 await nav('backtest');await p.waitForSelector('#btPlot svg');await shot('backtest');
 assert.match(await p.innerText('#btOutput'),/参数敏感性/);
 assert.match(await p.innerText('#btOutput'),/-10.59%/);
 await p.click('#preset100');await p.selectOption('#bt_start','2025-01-02');
 await p.selectOption('#bt_end','2025-12-31');await p.selectOption('#bt_step','10');
 await p.selectOption('#bt_gate','1');await p.fill('#bt_slip','7');
 await p.click('#btGo');
 await p.waitForFunction(()=>document.querySelector('#btMsg').innerText.includes('计算完成'));
 assert.match(await p.innerText('#btOutput'),/2025-01-02 至 2025-12-31/);
 await p.click('#simMode button:nth-child(2)');await p.click('#logMode button:last-child');
 await download('#navExport');await download('#tradeExport');
 await p.click('#guide');await p.waitForSelector('dialog[open]');await p.keyboard.press('Escape');
 await p.goto(url+'v1#factors');await p.waitForSelector('#modules .allSwitch');
 await p.goto(pathToFileURL(path.resolve('v2.html')).href);
 for(const width of [1440,768,390]){
  await p.setViewportSize({width,height:850});
  for(const tab of ['market','rank','factor','backtest']){
   await nav(tab);await p.waitForSelector('#'+tab+' .card');
   await p.waitForTimeout(140);
   const s=await p.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
   assert(s[0]<=s[1]+1,tab+': overflow '+s);
   if(width===390)await shot('mobile-'+tab);
   if(tab==='rank')assert.equal(await p.locator('#rTable button').count(),30);
   if(tab==='backtest'){
    assert(await p.isDisabled('#btGo'));await p.click('#preset50');assert.match(await p.innerText('#btOutput'),/10.79%/);
   }
  }
 }
 assert.deepEqual(errors,[]);console.log('V2 浏览器检查通过')
 }finally{console.log('浏览器错误',errors);await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
