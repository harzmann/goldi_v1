import asyncio,base64,io
from datetime import timedelta
import pytest
from PIL import Image,PngImagePlugin
from sqlalchemy import select
from test_api import setup,login
from backend.goldi.models import *
from backend.goldi.provider import metrics
from backend.goldi.retention import save_rules
from backend.goldi.companion import summary,zone_distance

def mapping(**changes):return {'key':'custom.backup','parameter':'io67','label':'Backupspannung','unit':'V','scale':.001,'offset':0,'invalid':[],**changes}

def test_customer_sensor_management_discovery_and_empty_mapping(setup):
    app,c,secret,ids=setup;login(c,secret);path=f"/api/vehicles/{ids['va']}"
    async def latest(imei,cfg):return {'at':now().isoformat()+'Z','metrics':metrics({'io67':'3901','io84':'520'},cfg),'parameters':{'io67':'3901','io84':'520'}}
    app.state.provider.latest=latest
    result=c.get(path+'/sensor-management').json();assert {'parameter':'io67','raw':'3901'} in result['parameters']
    fuel=next(p for p in result['presets'] if p['parameter']=='io84');assert fuel['scale']==.1 and fuel['unit']=='l'
    r=c.put(path+'/sensor-management',json={'sensors':[mapping(offset=.1)]});assert r.status_code==200,r.text
    data=c.get(path+'/latest').json();assert data['provider']['metrics']['custom.backup']['value']==4.001
    assert 'sensor:gps:custom.backup' not in data['dashboard']['widgets'] and any(s['id']=='sensor:gps:custom.backup' for s in data['dashboard']['sensors'])
    assert c.put(path+'/sensor-management',json={'sensors':[]}).json()['sensors']==[]
    assert c.get(path+'/latest').json()['provider']['metrics']=={}
    assert 'sensor:gps:custom.backup' not in c.get(path+'/dashboard').json()['widgets']

def test_sensor_management_validation_scope_and_atomic_configuration(setup):
    app,c,secret,ids=setup;login(c,secret);path=f"/api/vehicles/{ids['va']}"
    for row in (mapping(parameter='../password'),mapping(scale='eval(1)'),mapping(label='Name\nBad'),mapping(key='_goldi_config')):
        assert c.put(path+'/sensor-management',json={'sensors':[row]}).status_code==422
    assert c.put(path+'/sensor-management',json={'sensors':[mapping(),mapping()]}).status_code==422
    assert c.put(f"/api/vehicles/{ids['vb']}/sensor-management",json={'sensors':[mapping()]}).status_code==404
    assert c.get(f"/api/vehicles/{ids['vb']}/sensor-management").status_code==404
    assert c.put(path+'/configuration',json={'name':'Renamed','source':'direct','labels':{},'mappings':[mapping()]}).status_code==403
    result=c.put(path+'/configuration',json={'name':'Renamed','source':'gps_reference','labels':{},'mappings':[mapping()]});assert result.status_code==200
    assert result.json()['name']=='Renamed' and result.json()['sensors'][0]['parameter']=='io67'
    c.headers.pop('X-CSRF-Token');assert c.put(path+'/sensor-management',json={'sensors':[]}).status_code==403

def test_history_rescaling_and_expired_raw_never_mix_old_mapping(setup):
    app,c,secret,ids=setup;login(c,secret);at=now()-timedelta(days=2)
    with app.state.DB() as db:
        db.add(ProviderSensor(vehicle_id=ids['va'],fingerprint='raw',at=at,metrics=metrics({'io66':'12500'})))
        db.add(TrackRecord(vehicle_id=ids['va'],source='gps',fingerprint='raw',at=at,payload=[at.isoformat()+'Z',48,9,0,0,0,{'io66':'12500'}]));db.commit()
    path=f"/api/vehicles/{ids['va']}"
    assert c.put(path+'/sensor-management',json={'sensors':[mapping(key='tracker.supply',parameter='io66',scale=.01,offset=1)]}).status_code==200
    assert c.get(path+'/history?hours=168').json()['provider'][0]['metrics']['tracker.supply']['value']==126
    with app.state.DB() as db:save_rules(db,'vehicle',ids['va'],{'gps_cache_days':1});db.commit()
    assert c.get(path+'/history?hours=168').json()['provider'][0]['metrics']=={}

def photo():
    out=io.BytesIO();metadata=PngImagePlugin.PngInfo();metadata.add_text('Comment','private-camera-location');Image.new('RGB',(20,10),'blue').save(out,format='PNG',pnginfo=metadata)
    return base64.b64encode(out.getvalue()).decode()

def test_photo_customer_upload_metadata_sanitizing_scope_delete(setup):
    app,c,secret,ids=setup;login(c,secret);path=f"/api/vehicles/{ids['va']}/image"
    result=c.put(path,json={'data_b64':photo()});assert result.status_code==200 and result.json()['image_version']
    response=c.get(path);assert response.status_code==200 and response.headers['content-type']=='image/jpeg'
    assert b'private-camera-location' not in response.content
    assert c.get(f"/api/vehicles/{ids['vb']}/image").status_code==404
    assert c.put(f"/api/vehicles/{ids['vb']}/image",json={'data_b64':photo()}).status_code==404
    assert c.delete(path).json()['image_version'] is None
    assert c.get(path).status_code==404
    assert c.put(path,json={'data_b64':base64.b64encode(b'<svg onload="alert(1)"/>').decode()}).status_code==422
    c.headers.pop('X-CSRF-Token');assert c.put(path,json={'data_b64':photo()}).status_code==403

def test_photo_decompression_bound(setup):
    app,c,secret,ids=setup;login(c,secret);out=io.BytesIO();Image.new('RGB',(3000,3000),'white').save(out,format='PNG')
    assert c.put(f"/api/vehicles/{ids['va']}/image",json={'data_b64':base64.b64encode(out.getvalue()).decode()}).status_code==422

def test_large_photo_and_cache_policy_work_with_mounted_preview(setup):
    import os
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    app,c,secret,ids=setup;login(c,secret);root=FastAPI();root.mount('/goldi',app)
    mounted=TestClient(root);mounted.cookies.update(c.cookies);mounted.headers['X-CSRF-Token']=c.headers['X-CSRF-Token']
    out=io.BytesIO();Image.frombytes('RGB',(300,300),os.urandom(270000)).save(out,format='PNG');encoded=base64.b64encode(out.getvalue()).decode();assert len(encoded)>65536
    path=f"/goldi/api/vehicles/{ids['va']}/image"
    response=mounted.put(path,json={'data_b64':encoded});assert response.status_code==200,response.text
    assert mounted.get(path).headers['cache-control']=='no-store'

def test_companion_projection_scopes_places_and_keeps_zero_values():
    class GPS:
        calls=[]
        async def request(self,command,ttl):
            self.calls.append(command)
            if command.startswith('GET_ADDRESS'):return 'Teststraße'
            if command=='USER_GET_MARKERS':return {'private':{'name':'Other customer','lat':48,'lng':9},'own':{'name':'Own place','lat':48.001,'lng':9}}
            return {'zone':{'name':'Own zone','vertices':'47.99,8.99,48.01,8.99,48.01,9.01,47.99,9.01'}}
    gps=GPS();data={'at':now().isoformat()+'Z','received_at':(now()-timedelta(minutes=6)).isoformat()+'Z','speed':0,'details':{'plate_number':'TEST1','odometer':'60349.4','altitude':0,'angle':0},'location':{'available':True,'valid':False,'lat':48.,'lng':9.}}
    result=asyncio.run(summary(gps,data,{'marker_ids':['own'],'zone_ids':['zone']}))
    assert result['plate']=='TEST1' and result['speed_kmh']==0 and result['altitude_m']==0 and result['angle_deg']==0
    assert result['odometer_km']==60349.4 and not result['online'] and result['address']=='Teststraße'
    assert result['nearest_marker']['name']=='Own place' and result['nearest_zone']['distance_km']==0
    result=asyncio.run(summary(gps,data,{}));assert result['nearest_marker'] is None and result['nearest_zone'] is None
    assert zone_distance(48,9,'47.99,8.99,48.01,8.99,48.01,9.01,47.99,9.01')==0
    assert zone_distance(49,9,'bad') is None

def test_context_permissions_are_admin_only(setup):
    app,c,secret,ids=setup;login(c,secret)
    assert c.get(f"/api/vehicles/{ids['va']}/provider-context").status_code==403
    assert c.put(f"/api/vehicles/{ids['va']}/provider-context",json={'marker_ids':['other']}).status_code==403

def test_direct_tracker_companion_without_shared_provider_access():
    from backend.goldi.companion import direct_latest
    at=now();record={'measured_at':at.isoformat()+'Z','time_valid':True,'events':[{'parameters':{'io16':60349400},'position':{'lat':48,'lng':9,'valid':False,'speed':0,'altitude':0,'angle':0}}]}
    data=direct_latest([{'latest':record,'last_seen':at}]);result=asyncio.run(summary(None,data,{}))
    assert result['odometer_km']==60349.4 and result['speed_kmh']==0
    assert result['address'] is None and not result['location']['valid']
    assert result['location']['source']=='direct'
