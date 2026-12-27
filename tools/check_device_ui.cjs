const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(path.join(process.env.LOCALAPPDATA,'goldi-dev/browser/node_modules/playwright'));
const root=path.resolve('frontend/device-dist');
let loggedIn=false,saved=false,wifiSaved=false,storageState='ready',storageAction='',flashAvailable=true;
let configuration={version:2,revision:3,edit_id:'',pending_local:false,sample_interval_s:60,wifi:{ssid:'Test-WLAN',has_password:true},devices:[{id:'one',template:'victron-shunt',name:'Test-Shunt',mac:'AA:BB:CC:DD:EE:01',enabled:true,has_key:true,stale_after_s:300}],templates:[{id:'victron-shunt',name:'Victron SmartShunt',key:true},{id:'teltonika-eye',name:'Teltonika EYE Sensor'}]};
const value={name:'Test-Shunt',source:'victron',voltage_v:12.8,current_a:0,soc_percent:85,received_at:null};
const server=http.createServer(async(req,res)=>{
 try{
  const u=new URL(req.url,'http://localhost');let body='';for await(const part of req)body+=part;
  const json=data=>{res.setHeader('Content-Type','application/json');res.end(JSON.stringify(data))};
  if(u.pathname==='/local/login'){const data=JSON.parse(body);assert(data.browser_time>1767225600&&data.password==='synthetic-password'&&data.code==='123456');loggedIn=true;return json({token:'synthetic-local-session'});}
  if(u.pathname.startsWith('/local/')){
   if(!loggedIn||req.headers.authorization!=='Bearer synthetic-local-session'){res.statusCode=401;return json({error:'Bitte anmelden'});}
   if(u.pathname==='/local/status')return json({version:'0.5.0',time_source:'browser',storage_ok:storageState==='ready',storage_state:storageState,flash_available:flashAvailable,flash_state:flashAvailable?'ready':'full_or_reserved',flash_records:4,flash_payload_bytes:2048,flash_payload_limit_bytes:32768,ram_buffer_records:storageState==='ready'?0:3,ram_buffer_bytes:1500,journal_budget_bytes:1073741824,history_records:50,queue_depth:2,lost_untransmitted:3,access_point:true,filesystem_used_bytes:1048576,filesystem_total_bytes:8126464,metrics:{one:value}});
   if(u.pathname==='/local/storage'){const data=JSON.parse(body);storageAction=data.operation;if(data.operation==='replace')assert(data.confirm===true);storageState=data.operation==='eject'?'paused':'ready';return json({ok:true});}
   if(u.pathname==='/local/history')return json({records:u.searchParams.has('before')?[]:[{sequence:'7',acknowledged:true,data:{time_valid:false,metrics:{one:value}}}],next_before:u.searchParams.has('before')?'':'7'});
   if(u.pathname==='/local/configuration'&&req.method==='POST'){const data=JSON.parse(body);assert(data.sample_interval_s===120&&data.revision===3&&!data.devices[0].key);configuration={...configuration,...data,pending_local:true,edit_id:'new-change'};saved=true;return json({ok:true});}
   if(u.pathname==='/local/configuration')return json(configuration);
   if(u.pathname==='/local/wifi'){const data=JSON.parse(body);assert(data.ssid==='Neues Test-WLAN'&&data.password==='synthetic-wifi-pass');wifiSaved=true;return json({ok:true,notice:'WLAN wird geprüft.'});}
   if(u.pathname==='/local/logout'){loggedIn=false;return json({});}
   res.statusCode=404;return json({});
  }
  const relative=u.pathname==='/'?'device.html':u.pathname.slice(1),file=path.resolve(root,relative);if(!file.startsWith(root+path.sep)){res.statusCode=404;return res.end();}
  res.setHeader('Content-Type',file.endsWith('.js')?'application/javascript':file.endsWith('.css')?'text/css':'text/html');res.end(fs.readFileSync(file));
 }catch(e){res.statusCode=500;res.end(String(e));}
});
(async()=>{await new Promise(r=>server.listen(0,'127.0.0.1',r));const browser=await chromium.launch();const page=await browser.newPage({viewport:{width:1440,height:1000}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 try{
  await page.goto('http://127.0.0.1:'+server.address().port);await page.getByLabel('Lokales Passwort').fill('synthetic-password');await page.getByLabel('Authenticator-Code').fill('123456');await page.getByRole('button',{name:'Anmelden mit 2FA'}).click();await page.getByRole('heading',{name:'Test-Shunt'}).waitFor();
  assert(await page.getByText('Browserzeit',{exact:false}).count());assert(await page.getByText('0',{exact:true}).count());
  await page.screenshot({path:'docs/screenshots/device-pilot-live.png',fullPage:true});
  await page.getByRole('button',{name:'Historie',exact:true}).click();await page.getByText('Messzeit unbekannt',{exact:false}).waitFor();await page.locator('.device-history summary').click();await page.getByRole('button',{name:'Ältere Daten'}).click();await page.getByText('Keine weiteren Datensätze vorhanden.').waitFor();
  await page.getByRole('button',{name:'Einrichtung',exact:true}).click();await page.getByLabel('Aufzeichnungsintervall · Sekunden').fill('120');await page.getByRole('button',{name:'Einstellungen speichern',exact:true}).click();await page.getByRole('status').filter({hasText:'Einstellungen lokal gespeichert'}).waitFor();assert(saved);
  await page.getByLabel('WLAN-Name',{exact:true}).fill('Neues Test-WLAN');await page.getByLabel('WLAN-Passwort',{exact:true}).fill('synthetic-wifi-pass');await page.getByRole('button',{name:'WLAN prüfen und speichern'}).click();await page.getByRole('status').filter({hasText:'WLAN wird geprüft'}).waitFor();assert(wifiSaved);
  await page.screenshot({path:'docs/screenshots/device-pilot-settings.png',fullPage:true});
  await page.setViewportSize({width:390,height:844});assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));await page.screenshot({path:'docs/screenshots/device-pilot-mobile.png',fullPage:true});
  await page.getByRole('button',{name:'Livewerte',exact:true}).click();await page.getByRole('button',{name:'SD aushängen',exact:true}).click();await page.getByRole('status',{exact:false}).filter({hasText:/^SD ausgehängt$/}).waitFor();assert.equal(storageAction,'eject');await page.getByText('Neue Messungen werden dauerhaft',{exact:false}).waitFor();assert(await page.getByText('4 Datensätze · 2.0 / 32 KiB',{exact:false}).count());assert(await page.getByText('3 / 8 Datensätze',{exact:false}).count());
  flashAvailable=false;await page.getByRole('button',{name:'Aktualisieren',exact:true}).click();await page.getByText('Nur der flüchtige RAM-Puffer bleibt',{exact:false}).waitFor();flashAvailable=true;
  page.once('dialog',d=>d.accept());await page.getByRole('button',{name:'Leere Ersatzkarte verwenden'}).click();await page.getByRole('status',{exact:false}).filter({hasText:/^SD bereit$/}).waitFor();assert.equal(storageAction,'replace');await page.getByRole('button',{name:'SD erneut prüfen'}).click();await page.getByRole('status').filter({hasText:'SD-Prüfung vorgemerkt.'}).waitFor();assert.equal(storageAction,'retry');assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
  await page.getByRole('button',{name:'Abmelden',exact:true}).click();await page.getByRole('button',{name:'Anmelden mit 2FA'}).waitFor();assert.deepEqual(errors,[]);
  console.log('Device UI: browser time, zero value, history, masked configuration, Wi-Fi form, SD eject/retry/replacement, persistent Flash and double-fault RAM warnings, mobile layout and logout passed (synthetic transport).');
 }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
