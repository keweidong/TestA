const {chromium}=require('playwright'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
 const errors=[];
 try{
 const p=await browser.newPage({viewport:{width:1440,height:980},acceptDownloads:true});
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.status()+" "+r.url())});
 p.setDefaultTimeout(7000);
 const url=process.argv[2]||'http://127.0.0.1:8779/';
 const loadPage=async route=>{await p.goto(url+'#'+route);await p.waitForSelector('#'+route+' h1')};
 const key=async(id,k)=>p.click('#'+id+' [data-key="'+k+'"]');
 const count=async(id,n)=>assert.equal(await p.locator('#'+id+' tbody tr').count(),n,id);
 const shot=async s=>p.screenshot({path:'reports/v4-'+s+'.png'});
 async function dl(sel){
   const [file]=await Promise.all([p.waitForEvent('download'),p.click(sel)]);
   assert.match(file.suggestedFilename(),/\.csv$/);
   assert.ok(fs.statSync(await file.path()).size>80)
 }
 await loadPage('overview');await shot('overview');
 for(const k of ['dd','count','fee','net']){await key('mode4',k);assert.equal(await p.locator('#curve4 svg').count(),1)}
 await p.selectOption('#era4','1');await dl('#export4');
 await p.click('#eras4 button');await p.waitForSelector('#small4 svg');await key('detailChart','dd');await dl('#detailCsv');await p.click('#close');
 await p.click('#rule');await p.click('#close');
 await loadPage('walk');await shot('walk');await count('walkTable',26);await count('foldList',26);
 await p.click('#tiles button');assert.match(await p.innerText('#dialogBody'),/校准信号/);await p.click('#close');
 for(const [l,n] of [[63,147],[126,144],[242,139]]){await key('types',l);await count('walkTable',n)}
 await dl('#walkCsv');
 await loadPage('regimes');await shot('regimes');await dl('#envCsv');
 await key('envLen',242);await key('envLen',126);await key('envLen',63);
 await p.click('.matrix .weak');await p.waitForSelector('#walkTable:visible');await count('walkTable',10);
 await p.click('#reset4');await count('walkTable',147);
 await loadPage('paper');await p.waitForSelector('#positions4');await shot('paper');
 await dl('#paperCsv');
 await key('ledgerTabs','orders');await p.click('#orderNext');await key('orderFilter','block');await dl('#paperCsv');
 await key('ledgerTabs','nav');await p.waitForSelector('#equity4 svg');await key('comparePaper','dd');await dl('#paperCsv');
 await p.selectOption('#paperMenu','forward');await p.waitForSelector('#plan4');await count('plan4',50);await dl('#paperCsv');
 assert.ok(await p.isDisabled('#nextDay'));
 if(process.argv[3]==='--temporary-db'){
   await p.click('#newPaper');await p.fill('#pName','UI 回放');await p.fill('#pDate','2026-11-02');await p.click('#createNow');
   await p.waitForSelector('#newForm',{state:'hidden'});await p.waitForFunction(()=>!document.getElementById('nextDay').disabled);
   const userId=await p.inputValue('#paperMenu');assert.match(userId,/^[0-9a-f]{32}$/);
   for(const sel of ['#nextDay','#fiveDays','#toLast']){
     await Promise.all([p.waitForResponse(r=>r.url().endsWith('/v4/advance')),p.click(sel)]);
     await p.waitForSelector('#paperMenu:enabled');await p.waitForSelector('#positions4')
   }
   assert.ok(await p.isDisabled('#nextDay'));await p.reload();await p.waitForSelector('#paperMenu');
   await p.selectOption('#paperMenu',userId);await p.waitForSelector('h2:has-text("2026-12-16 收盘")');
   assert.ok(await p.isDisabled('#nextDay'))
 }
 for(const width of [360,390,768,1024,1280]){
   await p.setViewportSize({width,height:875});
   for(const route of ['overview','walk','regimes','paper']){
     await loadPage(route);if(route==='paper')await p.waitForSelector('#ledgerBody');
     const extra=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
     assert.ok(extra<2,route+' '+width+' overflow '+extra);
     if(width===390)await shot(route+'-mobile')
   }
 }
 await p.goto(pathToFileURL(path.resolve('v4.html')).href+'#paper');await p.waitForSelector('#positions4');
 assert.ok(await p.isDisabled('#nextDay'));await p.selectOption('#paperMenu','forward');await count('plan4',50);
 await p.click('nav a[href="#overview"]');await p.waitForSelector('#curve4 svg');
 assert.deepEqual(errors,[]);console.log('四页、筛选、弹窗、导出、离线模拟、五种屏宽及临时账本检查完成',process.argv[3]||'只读')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
