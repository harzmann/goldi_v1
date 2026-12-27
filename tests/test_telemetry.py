from datetime import timedelta
import copy,json,asyncio
import pytest
from sqlalchemy import select
from test_api import setup,login
from backend.goldi.models import *
from backend.goldi import telemetry,tracking,retention

class Provider:
    def __init__(self,value=13):self.value=value
    async def latest(self,imei,mapping):
        from backend.goldi.provider import metrics
        return {'at':now().isoformat()+'Z','received_at':now().isoformat()+'Z','provider_name':imei,'location':{'lat':48.1,'lng':9.2,'valid':True,'available':True,'at':now().isoformat()+'Z'},'parameters':{'temp':self.value,'io66':12500},'metrics':metrics({'temp':self.value,'io66':12500},mapping),'speed':35,'details':{}}
    async def locations(self,imeis):return {i:{'lat':48.1,'lng':9.2,'valid':True,'available':True,'at':now().isoformat()+'Z'} for i in imeis}
    async def history(self,imei,mapping,hours):return [{'at':now().isoformat()+'Z','metrics':(await self.latest(imei,mapping))['metrics']}]
    async def messages(self,imei,start,end):return [[(end-timedelta(seconds=1)).isoformat()+'Z',48.1,9.2,0,0,0,{'temp':self.value,'io66':12500,'loc_valid':1}]]

def prepare(setup):
    app,c,secret,ids=setup;login(c,secret);service=app.state.telemetry;service.legacy=Provider(11);service.provider_factory=lambda base,key:Provider(22)
    rows=c.get('/api/telemetry',params={'vehicle_id':ids['va']});assert rows.status_code==200,rows.text
    return app,c,ids,rows.json()[0]

def create(c,vehicle,name='GPS B',imei='123456789012345'):
    r=c.post('/api/telemetry',json={'vehicle_id':vehicle,'name':name,'imei':imei,'endpoint':'https://gps.example.test','api_key':'private-provider-key'});assert r.status_code==200,r.text;return r.json()

def test_telemetry_migration_keys_and_tenant_scope(setup):
    app,c,ids,a=prepare(setup);assert a['tracking'] and a['has_key']
    assert len(c.get('/api/telemetry',params={'vehicle_id':ids['va']}).json())==1
    assert c.get('/api/telemetry',params={'vehicle_id':ids['vb']}).status_code==404
    b=create(c,ids['va']);assert not b['tracking'] and 'private-provider-key' not in json.dumps(b)
    assert c.put('/api/telemetry/'+b['id']+'/tracking',json={'active':True}).status_code==409
    assert c.post('/api/telemetry/'+b['id']+'/check').status_code==200
    assert c.put('/api/telemetry/'+b['id']+'/tracking',json={'active':True}).status_code==200
    assert sum(r['tracking'] for r in c.get('/api/telemetry',params={'vehicle_id':ids['va']}).json())==1
    body={'vehicle_id':ids['va'],'name':'Renamed','imei':b['imei'],'endpoint':b['endpoint']}
    assert c.put('/api/telemetry/'+b['id'],json=body).json()['has_key']
    assert c.put('/api/telemetry/'+b['id'],json={**body,'endpoint':'https://other.example.test','api_key':'new-key'}).status_code==409
    assert c.post('/api/telemetry',json={**body,'vehicle_id':ids['vb'],'api_key':'own-key'}).status_code==404
    c.headers.pop('X-CSRF-Token');assert c.put('/api/telemetry/'+b['id']+'/tracking',json={'active':False}).status_code==403

def test_display_destinations_and_disabled_tracking(setup):
    app,c,ids,a=prepare(setup)
    defs=[{'key':'own.temp','parameter':'temp','label':'Heckgarage','unit':'°C','scale':1,'own_widget':True,'companion':True,'energy':False},{'key':'supply','parameter':'io66','label':'Bordnetz','unit':'V','scale':.001,'own_widget':False,'companion':True,'energy':True}]
    assert c.put('/api/telemetry/'+a['id']+'/sensors',json={'sensors':defs}).status_code==200
    config=c.get('/api/vehicles/'+ids['va']+'/dashboard').json();assert 'sensor:gps:own.temp' in {s['id'] for s in config['sensors']}
    assert 'sensor:gps:supply' not in {s['id'] for s in config['sensors']} and 'sensor:gps:own.temp' not in config['widgets']
    assert c.put('/api/vehicles/'+ids['va']+'/dashboard',json={'widgets':['sensor:gps:own.temp','energy','map']}).status_code==200
    latest=c.get('/api/vehicles/'+ids['va']+'/latest').json();assert latest['energy_values'][0]['value']==12.5
    assert {s['label'] for s in latest['companion']['sensors']}=={'Heckgarage','Bordnetz'}
    assert c.put('/api/telemetry/'+a['id']+'/tracking',json={'active':False}).status_code==200
    latest=c.get('/api/vehicles/'+ids['va']+'/latest').json();assert latest['provider']['location'] is None and latest['companion']['location'] is None
    assert latest['energy_values'][0]['value']==12.5
    assert c.get('/api/vehicles/positions').json()['positions'][0]['location'] is None
    assert c.get('/api/vehicles/'+ids['va']+'/tracking',params={'start':(now()-timedelta(days=1)).isoformat(),'end':now().isoformat()}).status_code==409
    assert c.post('/api/vehicles/'+ids['va']+'/tracking-range',json={'start':'2026-12-01T10:00','end':'2026-12-01T11:00'}).status_code==409
    assert 'map' not in latest['dashboard']['widgets'] and 'sensor:gps:own.temp' in latest['dashboard']['widgets']

def test_bluetooth_channels_before_receipt_and_victron_energy_only(setup):
    app,c,ids,a=prepare(setup);c.get('/api/centrals')
    rows=[{'id':'door','template':'shelly-door-zb','name':'Eingang','mac':'AA:BB:CC:DD:EE:01'},{'id':'shunt','template':'victron-shunt','name':'Batterie','mac':'AA:BB:CC:DD:EE:02','key':'a'*32}]
    assert c.put('/api/centrals/'+ids['da']+'/configuration',json={'devices':rows}).status_code==200
    cfg=c.get('/api/vehicles/'+ids['va']+'/dashboard').json();channels=cfg['sensors'];door=next(s for s in channels if s['id'].endswith('bthome:door.contact_open'))
    assert door['kind']=='binary' and not door['observed'] and door['on_label']=='Offen'
    assert door['source_type']=='bluetooth' and 'AA:BB:CC:DD:EE:01' in door['source_label']
    assert door['source_group_id']=='bluetooth:'+ids['da'] and door['device_group_id']=='door'
    assert door['device_group_label']=='Eingang · AA:BB:CC:DD:EE:01'
    gps=next(s for s in channels if s['id']=='sensor:gps:eye.temperature.1');assert gps['source_type']=='gps-server' and '111111111111111' in gps['source_label']
    assert gps['source_group_id'].startswith('gps:') and gps['device_group_id']=='111111111111111'
    assert not any('victron:' in s['id'] for s in channels)
    assert door['id'] not in cfg['widgets']
    assert c.put('/api/vehicles/'+ids['va']+'/dashboard',json={'widgets':[door['id']]}).status_code==200
    latest=c.get('/api/vehicles/'+ids['va']+'/latest').json();assert len([v for v in latest['energy_values'] if 'victron:' in v['id']])==3

def test_tracking_source_intervals_cache_and_retention(setup,monkeypatch):
    app,c,ids,a=prepare(setup);b=create(c,ids['va']);c.post('/api/telemetry/'+b['id']+'/check');base=now()-timedelta(hours=1)
    monkeypatch.setattr(telemetry,'now',lambda:base+timedelta(minutes=20));c.put('/api/telemetry/'+b['id']+'/tracking',json={'active':True})
    monkeypatch.setattr(telemetry,'now',lambda:base+timedelta(minutes=40));c.put('/api/telemetry/'+a['id']+'/tracking',json={'active':True})
    with app.state.DB() as db:
        for cid,minute in [(a['id'],10),(a['id'],30),(b['id'],30),(a['id'],50)]:
            at=base+timedelta(minutes=minute);track=TrackRecord(vehicle_id=ids['va'],source='gps',fingerprint=cid+str(minute),at=at,lat=48.1,lng=9.2,speed=0,gps_valid=True,payload=[]);db.add(track);db.flush();db.add(TelemetryOrigin(kind='track',record_id=track.id,connection_id=cid))
        db.commit()
    r=c.get('/api/vehicles/'+ids['va']+'/tracking',params={'start':base.isoformat(),'end':now().isoformat()});assert r.status_code==200,r.text
    assert r.json()['points']==3 and len(r.json()['segments'])==3
    assert [s[0]['connection_id'] for s in r.json()['segments']]==[a['id'],b['id'],a['id']]
    monkeypatch.setattr(telemetry,'now',now)
    result=asyncio.run(telemetry.sync_cache(app.state.telemetry,max_days=2));assert result['days']==2
    retention.housekeeping(app.state.DB,now()+timedelta(days=366))
    with app.state.DB() as db:assert not list(db.scalars(select(TelemetryOrigin))) and not list(db.scalars(select(TelemetryDay)))

@pytest.mark.parametrize('url',['http://gps.example','https://user:pass@gps.example','https://127.0.0.1','https://[::1]','https://localhost','https://gps.example?key=secret'])
def test_invalid_provider_endpoint(url):
    with pytest.raises(Exception):telemetry.endpoint(url)

def test_provider_dns_pin_and_private_dns_rejection(monkeypatch):
    async def check():
        loop=asyncio.get_running_loop()
        async def public(*a,**kw):return [(2,1,6,'',('1.1.1.1',443))]
        monkeypatch.setattr(loop,'getaddrinfo',public)
        target,host,sni=await telemetry.safe_target('https://gps.example/api-root');assert target=='https://1.1.1.1/api-root' and host==sni=='gps.example'
        async def private(*a,**kw):return [(2,1,6,'',('192.168.1.1',443))]
        monkeypatch.setattr(loop,'getaddrinfo',private)
        from backend.goldi.provider import ProviderError
        with pytest.raises(ProviderError):await telemetry.safe_target('https://gps.example')
    asyncio.run(check())

@pytest.mark.parametrize('path',['latest','history'])
def test_inflight_response_cannot_restore_disabled_tracking(setup,path):
    import threading
    from concurrent.futures import ThreadPoolExecutor
    app,c,ids,a=prepare(setup);started=threading.Event();release=threading.Event();provider=app.state.telemetry.legacy
    original=getattr(provider,path)
    async def delayed(*args):
        started.set();await asyncio.to_thread(release.wait,5)
        return await original(*args)
    setattr(provider,path,delayed)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(c.get,'/api/vehicles/'+ids['va']+'/'+path)
        assert started.wait(5)
        try:assert c.put('/api/telemetry/'+a['id']+'/tracking',json={'active':False}).status_code==200
        finally:release.set()
        assert future.result().status_code==409


def test_migration_preserves_existing_cache_and_dashboard(setup):
    app,c,secret,ids=setup;stamp=now()-timedelta(minutes=1)
    with app.state.DB() as db:
        user=db.scalar(select(User).where(User.email=='a@test.local'))
        db.add(DashboardPreference(user_id=user.id,vehicle_id=ids['va'],widgets=['sensor:gps:eye.temperature.1','map']))
        db.add(SensorSeen(vehicle_id=ids['va'],key='sensor:gps:eye.temperature.1',label='Heckgarage',unit='°C',first_seen=stamp,last_seen=stamp))
        track=TrackRecord(vehicle_id=ids['va'],source='gps',fingerprint='old-route',at=stamp,lat=48.1,lng=9.2,speed=0,gps_valid=True,payload=[]);db.add(track)
        sample=ProviderSensor(vehicle_id=ids['va'],fingerprint='old-route',at=stamp,metrics={'eye.temperature.1':{'value':12,'unit':'°C','quality':'valid'}});db.add(sample);db.flush();track_id=track.id;sample_id=sample.id;db.commit()
    app.state.telemetry.initialize();app.state.telemetry.initialize();login(c,secret)
    rows=c.get('/api/telemetry',params={'vehicle_id':ids['va']}).json();assert len(rows)==1 and rows[0]['tracking']
    assert c.get('/api/vehicles/'+ids['va']+'/dashboard').json()['widgets']==['sensor:gps:eye.temperature.1','map']
    with app.state.DB() as db:
        assert db.get(TelemetryOrigin,('track',track_id)).connection_id==rows[0]['id']
        assert db.get(TelemetryOrigin,('sensor',sample_id)).connection_id==rows[0]['id']

def test_first_refresh_does_not_duplicate_migrated_cache(setup):
    from backend.goldi.provider import metrics
    app,c,secret,ids=setup;clock=now();provider=Provider(11);app.state.telemetry.legacy=provider
    day=clock.replace(hour=0,minute=0,second=0,microsecond=0);row=asyncio.run(provider.messages('111111111111111',day,clock))[0];fp=retention.fingerprint(row)
    with app.state.DB() as db:
        db.add(TrackRecord(vehicle_id=ids['va'],source='gps',fingerprint=fp,at=retention.utc(row[0]),lat=row[1],lng=row[2],speed=0,gps_valid=True,payload=row))
        db.add(ProviderSensor(vehicle_id=ids['va'],fingerprint=fp,at=retention.utc(row[0]),metrics=metrics(row[6],{})));db.commit()
    app.state.telemetry.initialize();asyncio.run(telemetry.sync_cache(app.state.telemetry,max_days=1,clock=clock))
    with app.state.DB() as db:
        assert len(list(db.scalars(select(TrackRecord))))==1
        assert len(list(db.scalars(select(ProviderSensor))))==1
