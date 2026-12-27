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
  for(const [route,title] of [['/project/#web-ui-galerie','project'],['/project/web-ui.html','web-ui']]){
   await page.goto(base+route);
   const gallery=page.locator('table.screenshot-grid');assert.equal(await gallery.count(),1);
   assert.equal(await gallery.locator('img').count(),4);
   await page.waitForFunction(()=>[...document.querySelectorAll('.screenshot-grid img')].every(img=>img.complete&&img.naturalWidth===1600&&img.naturalHeight===1480));
   const names=await gallery.locator('img').evaluateAll(nodes=>nodes.map(img=>img.getAttribute('src')));
   assert.deepEqual(names,['screenshots/readme-overview.png','screenshots/readme-tracking.png','screenshots/readme-energy.png','screenshots/readme-local.png']);
   for(const viewport of [{width:1440,height:1000},{width:390,height:844}]){
    await page.setViewportSize(viewport);assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
    const cells=await gallery.locator('td:has(img)').evaluateAll(nodes=>nodes.map(n=>{const r=n.getBoundingClientRect();return{x:r.x,y:r.y,width:r.width}}));
    assert(cells[0].x<cells[1].x&&Math.abs(cells[0].y-cells[1].y)<1);
    assert(cells[2].x<cells[3].x&&Math.abs(cells[2].y-cells[3].y)<1&&cells[2].y>cells[0].y);
    await gallery.screenshot({path:`docs/screenshots/${title}-gallery-${viewport.width===390?'mobile':'desktop'}.png`});
   }
   for(const href of await gallery.locator('a').evaluateAll(nodes=>nodes.map(a=>a.getAttribute('href')))){
    const r=await page.request.get(new URL(href,page.url()).href);assert.equal(r.status(),200,href);assert(r.headers()['content-type'].startsWith('image/png'));
   }
   const info=page.getByRole('link',{name:'Demodaten und Victron-Quellen'});await info.click();
   await page.getByRole('heading',{name:'README-Demonstration: Energie und Tracking',exact:true}).waitFor();
  }
  assert.deepEqual(errors,[]);console.log('Both public 2x2 galleries, full-size image links, desktop/mobile layout and local demo documentation verified');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exit(1)});
