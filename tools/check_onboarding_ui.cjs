const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(path.join(process.env.LOCALAPPDATA,'goldi-dev/browser/node_modules/playwright'));
const header=fs.readFileSync('firmware/central/OnboardingPage.h','utf8'),html=header.split('R"HTML(')[1].split(')HTML"')[0];
const secret='JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP',ap='goldi_service#1205';let completed=false,failWrite=true,starts=0;
const server=http.createServer(async(req,res)=>{try{
 if(req.method==='GET'){res.setHeader('Content-Type','text/html; charset=utf-8');return res.end(html);}
 let body='';for await(const chunk of req)body+=chunk;const p=JSON.parse(body),reply=(code,data)=>{res.statusCode=code;res.setHeader('Content-Type','application/json');res.end(JSON.stringify(data));};
 if(completed)return reply(409,{error:'Einrichtung abgeschlossen.'});
 if(req.url==='/setup/start'){++starts;if(p.ap_password!==ap)return reply(401,{error:'WLAN-Passwort ungültig.'});return reply(200,{token:'setup-token',totp_secret:secret,totp_uri:'otpauth://totp/goldi:test?secret='+secret,ap_ssid:'goldi-test-Setup'});}
 assert.equal(req.url,'/setup/finish');assert.equal(req.headers.authorization,'Bearer setup-token');assert.equal(p.password,'my-local-password');assert.equal(p.ssid,'Test-WLAN');assert.equal(p.wifi_password,'wifi-password');assert.equal(p.device_id,'12345678-1234-1234-1234-123456789abc');assert.equal(p.device_token,'synthetic-portal-device-token');assert(p.browser_time>1767225600);
 if(p.code!=='123456')return reply(400,{error:'Authenticator-Code und Browserzeit prüfen.'});if(failWrite){failWrite=false;return reply(503,{error:'Einstellungen konnten nicht dauerhaft gespeichert werden. Bitte erneut versuchen.'});}
 completed=true;reply(200,{ok:true});
 }catch(e){res.statusCode=500;res.end(JSON.stringify({error:e.message}));}});
(async()=>{await new Promise(r=>server.listen(0,'127.0.0.1',r));const browser=await chromium.launch();const page=await browser.newPage({viewport:{width:390,height:844},acceptDownloads:true});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 try{
  await page.goto('http://127.0.0.1:'+server.address().port);await page.getByLabel('Passwort des Rückfall-WLANs').fill('wrong');await page.getByRole('button',{name:'Einrichtung starten'}).click();await page.getByRole('alert').filter({hasText:'WLAN-Passwort ungültig'}).waitFor();
  await page.getByLabel('Passwort des Rückfall-WLANs').fill(ap);await page.getByRole('button',{name:'Einrichtung starten'}).click();await page.getByText(secret,{exact:true}).waitFor();
  await page.getByLabel('Neues lokales Passwort',{exact:false}).fill('my-local-password');await page.getByLabel('Lokales Passwort wiederholen').fill('wrong-repeat');await page.getByLabel('Sechsstelliger Authenticator-Code').fill('123456');await page.getByLabel('WLAN-Name (SSID)').fill('Test-WLAN');await page.getByLabel('WLAN-Passwort',{exact:true}).fill('wifi-password');
  await page.getByLabel('Geräte-Zugangsdatei (JSON)').setInputFiles({name:'access.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({device_id:'12345678-1234-1234-1234-123456789abc',device_token:'synthetic-portal-device-token'}))});await page.getByText('Gerätezugang ausgewählt.').waitFor();await page.getByRole('checkbox').check();
  await page.getByRole('button',{name:'Einrichtung abschließen'}).click();await page.getByRole('alert').filter({hasText:'Passwörter stimmen nicht'}).waitFor();await page.getByLabel('Lokales Passwort wiederholen').fill('my-local-password');
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Lokale Zugangsdaten herunterladen'}).click();const file=await download;const access=JSON.parse(fs.readFileSync(await file.path(),'utf8'));assert.equal(access.password,'my-local-password');assert.equal(access.ap_password,ap);assert.equal(access.totp_secret,secret);assert(!access.device_token);
  await page.getByLabel('Sechsstelliger Authenticator-Code').fill('000000');await page.getByRole('button',{name:'Einrichtung abschließen'}).click();await page.getByRole('alert').filter({hasText:'Authenticator-Code und Browserzeit'}).waitFor();
  await page.getByLabel('Sechsstelliger Authenticator-Code').fill('123456');await page.getByRole('button',{name:'Einrichtung abschließen'}).click();await page.getByRole('alert').filter({hasText:'nicht dauerhaft gespeichert'}).waitFor();assert(await page.getByRole('button',{name:'Einrichtung abschließen'}).isVisible());
  assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));await page.getByRole('button',{name:'Einrichtung abschließen'}).click();await page.getByRole('heading',{name:'Einrichtung abgeschlossen'}).waitFor();assert(completed&&starts===2);assert.equal(await page.locator('#secret').textContent(),'');assert.equal(await page.locator('#password').inputValue(),'');assert.deepEqual(errors,[]);
  console.log('Setup UI: WLAN unlock, MFA enrollment, password confirmation, optional portal file, private download, validation/persistence retry, completion and mobile layout passed (synthetic transport).');
 }finally{await browser.close();await new Promise(r=>server.close(r));}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
