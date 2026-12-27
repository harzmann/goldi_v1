/* Reproducible screenshots of the real frontends with isolated synthetic HTTP responses.
   No production API, credentials, customer data or hardware is accessed. */
const http=require('node:http'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(path.join(process.env.LOCALAPPDATA,'goldi-dev/browser/node_modules/playwright'));
const ROOT=path.resolve(__dirname,'..'),OUT=path.join(ROOT,'docs/screenshots');
const END=Date.parse('2026-06-18T12:30:00Z'),at=new Date(END).toISOString();
const round=(x,n=2)=>Number(x.toFixed(n));
const defs=[
 ['solar','Ladestrom Solar','A','SmartSolar MPPT 100/30'],
 ['starter','Spannung Fahrzeugbatterie','V','BMV-712 · AUX'],
 ['house','Spannung Aufbaubatterie','V','BMV-712 · Hauptbatterie'],
 ['load','Entnahmestrom (berechnet)','A','Solarstrom − BMV-Nettostrom'],
 ['remaining','Restenergie Aufbau (Schätzung)','kWh','200 Ah · 12,8 V · SOC'],
 ['soc','Ladezustand Aufbau','%','BMV-712'],
 ['net','Nettostrom Aufbaubatterie','A','BMV-712 · positiv = Laden'],
 ['power','Solarleistung PV','W','SmartSolar MPPT 100/30']
];
function profile(i){
 const t=END-(96-i)*900000,h=(new Date(t).getUTCHours()+2+new Date(t).getUTCMinutes()/60)%24;
 const sun=Math.max(0,Math.sin((h-6)/14*Math.PI)),cloud=.88+.10*Math.sin(i*.47)-.13*Math.max(0,Math.sin(i*.91));
 const lastSun=Math.sin((14.5-6)/14*Math.PI),lastCloud=.88+.10*Math.sin(96*.47)-.13*Math.max(0,Math.sin(96*.91));
 const solar=i===96?18.6:round(Math.max(0,sun*cloud*18.6/(lastSun*lastCloud)));
 const load=i===96?7.4:round(5.7+1.5*Math.sin(i*.29)+(i%17<3?4.8:0));
 return {at:new Date(t).toISOString(),solar,load,net:round(solar-load),starter:round(h>=11.5&&h<12?14.12+.05*Math.sin(i):12.68+.035*Math.sin((i-96)*.35)),house:round(13.13+.29*solar/18.6-.015*Math.sin(i*.3))};
}
const samples=Array.from({length:97},(_,i)=>profile(i));
let soc=73.5;
for(let i=96;i>=0;i--){const s=samples[i];s.soc=round(soc);s.remaining=round(2.56*soc/100);s.power=round(s.solar*s.house/.95,0);if(i)soc-=(s.net+samples[i-1].net)/2*.25/200*100;}
const last=samples.at(-1);last.house=13.42;last.power=263;
let yieldToday=0,previousDay='';
for(let i=0;i<samples.length;i++){const s=samples[i],day=new Date(Date.parse(s.at)+7200000).toISOString().slice(0,10);if(day!==previousDay){yieldToday=0;previousDay=day;}else yieldToday+=(s.power+samples[i-1].power)/2*.25/1000;s.yield_today_kwh=round(yieldToday);}
assert.equal(round(last.solar-last.load),last.net);assert.equal(last.remaining,1.88);
assert(samples.every(s=>s.soc>0&&s.soc<100&&s.solar>=0&&s.solar<30));
const region={country:'DE',locale:'de-DE',timezone:'Europe/Berlin'};
const vehicle={id:'demo-camper',name:'DEMO · Reisecamper',imei:'900000000000712',source:'hybrid',tracking_enabled:true,regional:region,telemetry_revision:1};
const metric=(value,unit,label,source)=>({value,unit,label,source,quality:'valid',at});
const energies=defs.map(([id,label,unit,source])=>({id,label,unit,source,value:last[id],quality:'valid',at}));
const sensors=defs.map(([id,label,unit,source])=>({id:'sensor:gps:'+id,label,unit,observed:true,last_seen:at,source,source_label:source,kind:'number'}));
const dashboard={automatic:false,widgets:['sensor:gps:solar','sensor:gps:starter','sensor:gps:house','sensor:gps:remaining','history','map'],sensors};
const waypoints=[[47.6526,9.4804],[47.6591,9.4620],[47.6677,9.4417],[47.6743,9.4145],[47.6788,9.3913],[47.6858,9.3680],[47.6930,9.3401],[47.6982,9.3158],[47.6980,9.2956],[47.6914,9.2781]];
const points=[];
for(let i=0;i<waypoints.length-1;i++)for(let j=0;j<6;j++){const f=j/6;points.push({at:new Date(END-3*3600000+points.length*120000).toISOString(),lat:waypoints[i][0]+(waypoints[i+1][0]-waypoints[i][0])*f,lng:waypoints[i][1]+(waypoints[i+1][1]-waypoints[i][1])*f,speed:Math.round(42+27*Math.sin(i*.8+j*.2)**2),source:'gps',source_name:'Teltonika · DEMO',gps_valid:true});}
points.push({...points.at(-1),lat:47.6914,lng:9.2781,at:new Date(END-3*3600000+points.length*120000).toISOString(),speed:0});
const km=(a,b)=>{const rad=Math.PI/180,dy=(b.lat-a.lat)*rad,dx=(b.lng-a.lng)*rad;return 6371*2*Math.asin(Math.sqrt(Math.sin(dy/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin(dx/2)**2))};
let distanceKm=0;
points.forEach((p,i)=>{p.at=new Date(END-3*3600000+i*30000).toISOString();if(i){const d=km(points[i-1],p);distanceKm+=d;points[i-1].speed=Math.round(d*120)}});
distanceKm=round(distanceKm,1);
const location={lat:47.6914,lng:9.2781,available:true,valid:true,at:points.at(-1).at,source:'gps'};
const latest={vehicle,provider:{at,received_at:at,metrics:Object.fromEntries(defs.map(([id,label,unit,source])=>[id,metric(last[id],unit,label,source)]))},devices:[],energy_values:energies,dashboard,
 companion:{plate:'DEMO 712',tracker_imei:vehicle.imei,odometer_km:42816.7,online:true,age_seconds:8,speed_kmh:0,position_at:location.at,server_at:at,sensors:[]}};
const history={provider:samples.map(s=>({at:s.at,metrics:Object.fromEntries(defs.map(([id,label,unit])=>[id,metric(s[id],unit,label,'DEMO')]))})),direct:[],energy:samples.map(s=>({at:s.at,metrics:Object.fromEntries(defs.map(([id,label,unit])=>[id,metric(s[id],unit,label,'DEMO')]))}))};
const localMetrics={
 bmv:{name:'BMV-712 · Aufbaubatterie',source:'Victron · DEMO',received_at:at,voltage_v:13.42,aux_voltage_v:12.68,current_a:11.2,power_w:150.3,consumed_ah:-53,soc_percent:73.5},
 mppt:{name:'SmartSolar · Solaranlage',source:'Victron MPPT · DEMO',received_at:at,voltage_v:13.42,current_a:18.6,pv_power_w:263,yield_today_kwh:last.yield_today_kwh},
 reserve:{name:'Bilanz · berechnete Werte',source:'Demo: nur Solar als Ladequelle',received_at:at,load_current_a:7.4,remaining_ah:147,remaining_energy_kwh:1.88},
 cabin:{name:'Innenraum · EYE Sensor',source:'Bluetooth · DEMO',received_at:at,temperature_c:23.6,humidity_percent:48}
};
const unknown=[];
const server=http.createServer(async(req,res)=>{
 try{
  const u=new URL(req.url,'http://localhost'),p=u.pathname;
  const json=data=>{res.setHeader('Content-Type','application/json');res.end(JSON.stringify(data))};
  if(p==='/api/me')return json({role:'customer',email:'demo@example.test',csrf:'demo-only',regional:region});
  if(p==='/api/vehicles')return json([vehicle]);
  if(p==='/api/vehicles/positions')return json({positions:[{vehicle_id:vehicle.id,location}]});
  if(p.endsWith('/latest'))return json(latest);
  if(p.endsWith('/dashboard'))return json(dashboard);
  if(p.startsWith('/api/')&&p.endsWith('/history'))return json(history);
  if(p.endsWith('/tracking'))return json({segments:[points],points:points.length,distance_km:distanceKm,coverage:{completed_days:2,expected_days:2},retention:{gps_cache_days:90,teltonika_raw_days:365},unconfirmed_points:0});
  if(p==='/local/login')return json({token:'demo-session-only'});
  if(p==='/local/status')return json({version:'0.6.0 · DEMO',time_source:'ntp',wifi_connected:true,access_point:false,storage_ok:true,storage_state:'ready',flash_available:true,flash_state:'ready',flash_records:0,flash_payload_bytes:0,flash_payload_limit_bytes:262144,journal_budget_bytes:1073741824,history_records:17280,queue_depth:0,lost_untransmitted:0,flash_lost_unconfirmed:0,ram_buffer_records:0,filesystem_used_bytes:1048576,filesystem_total_bytes:8126464,metrics:localMetrics});
  if(p==='/local/history')return json({records:[],next_before:''});
  if(p.startsWith('/api/')||p.startsWith('/local/')){unknown.push(p);res.statusCode=404;return json({detail:'Unknown demo route'})}
  const name=p==='/'?'index.html':p==='/device.html'?'device.html':p.slice(1);
  let file=path.resolve(ROOT,'frontend/dist',name);
  if(name==='device.html'||!fs.existsSync(file))file=path.resolve(ROOT,'frontend/device-dist',name);
  if(!file.startsWith(path.resolve(ROOT,'frontend')+path.sep)||!fs.existsSync(file)){res.statusCode=404;return res.end()}
  const types={'.html':'text/html; charset=utf-8','.js':'application/javascript','.css':'text/css','.png':'image/png','.svg':'image/svg+xml'};
  res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');res.end(fs.readFileSync(file));
 }catch(error){res.statusCode=500;res.end(String(error))}
});
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const browser=await chromium.launch(),page=await browser.newPage({viewport:{width:1600,height:1480},locale:'de-DE',timezoneId:'Europe/Berlin'}),errors=[];
 page.on('pageerror',e=>errors.push(e.message));await page.clock.install({time:new Date(END)});
 const base='http://127.0.0.1:'+server.address().port;
 const capture=async name=>{await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:path.join(OUT,'readme-'+name+'.png')})};
 try{
  await page.goto(base);await page.getByText('Restenergie Aufbau (Schätzung)',{exact:true}).first().waitFor();
  await page.getByLabel('Messwert auswählen').selectOption('sensor:gps:solar');
  await page.waitForFunction(()=>document.querySelector('.chart polyline')?.getAttribute('points')?.split(' ').length>20);
  await page.waitForTimeout(1400);await capture('overview');
  await page.getByRole('button',{name:'Tracking',exact:true}).click();await page.getByRole('group',{name:'Karte mit Streckenverlauf'}).waitFor();
  await page.waitForFunction(()=>[...document.querySelectorAll('.leaflet-tile')].filter(i=>i.complete&&i.naturalWidth>0).length>3);await page.waitForTimeout(900);await capture('tracking');
  await page.getByRole('button',{name:'Energie & Verlauf',exact:true}).click();await page.getByRole('heading',{name:'Direkte Energiedaten'}).waitFor();
  await page.locator('.energy-panel select').selectOption('net');await page.waitForTimeout(250);await capture('energy');
  await page.goto(base+'/device.html');await page.getByLabel('Lokales Passwort').fill('demo-only-password');await page.getByLabel('Authenticator-Code').fill('123456');await page.getByRole('button',{name:'Anmelden mit 2FA'}).click();await page.getByRole('heading',{name:'BMV-712 · Aufbaubatterie'}).waitFor();await capture('local');
  assert.deepEqual(errors,[]);assert.deepEqual(unknown,[]);
  fs.writeFileSync(path.join(ROOT,'docs/readme-demo-data.json'),JSON.stringify({synthetic:true,at,assumptions:{battery_capacity_ah:200,battery_nominal_voltage_v:12.8,only_charging_source:'solar',no_unmetered_charging_sources:true},current:last,sample_count:samples.length,history:samples,route:{synthetic:true,points:points.length,distance_km:distanceKm,sample_interval_s:30},screenshots:['overview','tracking','energy','local'].map(n=>'readme-'+n+'.png')},null,2)+'\n');
  console.log('Captured four equal-sized demo screenshots; 97 nonconstant samples; solar/load/net balance verified');
 }catch(error){console.error((await page.locator('body').innerText()).slice(-2500));throw error}
 finally{await browser.close();await new Promise(resolve=>server.close(resolve))}
})().catch(error=>{console.error(error);server.close();process.exitCode=1});
