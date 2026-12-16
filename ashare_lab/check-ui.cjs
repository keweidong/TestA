const {chromium}=require('playwright'),fs=require('fs'),assert=require('node:assert/strict');
(async()=>{
const url=process.argv[2]||"http://127.0.0.1:18827/";
const small=url.includes('18827');
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:970},acceptDownloads:true});
 const errors=[];
 page.on("pageerror",e=>errors.push(e.message));
 await page.goto(url);
 await page.waitForSelector('#trend svg',{timeout:4500});
 console.log(await page.locator('#kpis').innerText());
 await page.screenshot({path:'reports/'+(small?'demo':'overview')+'.png'});
 await page.locator('#models button').nth(2).click();
 await page.locator('#metric button').nth(1).click();
 await page.selectOption('#period','2025');
 await page.selectOption('#venue',small?'SZ':'BJ');
 console.log(await page.locator('#sized').innerText());
 const d=page.waitForEvent('download',{timeout:3000});await page.click('#exportScores');assert.match((await d).suggestedFilename(),/csv$/);
 await page.click('nav [data-page="stock"]');
 await page.locator('#search').fill(small?'000001':'600036');
 const count=await page.locator('#stockRows button').count();
 console.log('matches',count);
 await page.locator('#stockRows button').first().click();
 await page.waitForSelector('#detailsExtra table',{timeout:8000});
 console.log((await page.locator('#detailBody').innerText()).slice(0,220));
 await page.click('#closeDetail');
 await page.click('nav [data-page="factors"]');
 await page.click('.allSwitch');
 console.log(await page.locator('#countFactor').innerText());
 if(small){
    await page.click('#run');
    await page.waitForSelector('#trialResult table',{timeout:30000});
    console.log('trial',await page.locator('#runStatus').innerText());
 }
 await page.click('nav [data-page="quality"]');
 console.log((await page.locator('#qualityBody').innerText()).slice(0,160));
 await page.setViewportSize({width:390,height:844});
 for(const p of ['quality','factors','stock','compare']){
    await page.click('nav [data-page="'+p+'"]');
    await page.waitForTimeout(160);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true,p+' overflow');
 }
 if(!small)await page.screenshot({path:'reports/mobile.png'});
 assert.deepEqual(errors,[]);
 console.log('ui checks OK');
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
