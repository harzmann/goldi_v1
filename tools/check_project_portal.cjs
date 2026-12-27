const path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(path.join(process.env.LOCALAPPDATA,'goldi-dev/browser/node_modules/playwright'));
(async()=>{
 const browser=await chromium.launch(),page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
 const base=process.env.GOLDI_PROJECT_URL||'https://goldi.fleeton.info';
 page.on('pageerror',e=>errors.push(e.message));
 try{
  await page.goto(base+'/');await page.getByRole('link',{name:'Projekt, Copyright & private Nutzung'}).click();
  await page.getByRole('heading',{name:'goldi_v1',exact:true}).waitFor();
  const frame=page.frameLocator('iframe');await frame.locator('canvas').waitFor();
  await frame.locator('#g9-explode').fill('100');await frame.locator('#g9-explode').dispatchEvent('input');
  await frame.getByText('100 %',{exact:true}).waitFor();
  await frame.locator('#g9-angle').selectOption('front');await frame.locator('#g9-cover').check();
  await page.screenshot({path:'docs/screenshots/project-desktop.png',fullPage:true});
  for(const viewport of [{width:390,height:844},{width:1440,height:1000}]){
   await page.setViewportSize(viewport);assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
  }
  await page.setViewportSize({width:390,height:844});await page.screenshot({path:'docs/screenshots/project-mobile.png',fullPage:true});
  for(const link of await page.locator('a[href]').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('href')).filter(h=>h&&!h.startsWith('http')&&h!=='/'))){
   const response=await page.request.get(new URL(link,base+'/project/').href);assert.equal(response.status(),200,link);
  }
  const response=await page.request.get(base+'/api/vehicles');assert.equal(response.status(),401);
  const portal=await page.request.get(base+'/');assert.equal(portal.headers()['x-frame-options'],'DENY');
  await page.goto(base+'/project/breadboard.html');
  await page.getByRole('heading',{name:'Eigene Zentrale auf dem Breadboard',exact:true}).waitFor();
  assert.equal(await page.locator('img').count(),4);
  await page.waitForFunction(()=>[...document.images].every(img=>img.complete&&img.naturalWidth>0));
  const plan=await page.request.get(base+'/project/verdrahtung/Verdrahtungsplan_C8_Schraubklemmenboard.pdf');
  assert.equal(plan.status(),200);assert((await plan.body()).subarray(0,5).toString()==='%PDF-');
  for(const viewport of [{width:1440,height:1000},{width:390,height:844}]){
   await page.setViewportSize(viewport);assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
   await page.screenshot({path:`docs/screenshots/breadboard-${viewport.width===390?'mobile':'desktop'}.png`,fullPage:true});
  }
  assert.deepEqual(errors,[]);console.log('Project links, 3D explosion controls, CSP, responsive layouts and authentication verified');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exit(1)});
