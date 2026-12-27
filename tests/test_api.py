from datetime import timedelta
import json, time
import pytest, pyotp
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from backend.goldi.app import create_app, Settings
from backend.goldi.models import User,Tenant,Vehicle,Device,Batch,Job,Challenge,CentralEvent,CentralState,now
from backend.goldi.security import passwords,digest

class Provider:
    async def latest(self,imei,mapping): return {'at':'2026-12-23 01:00:00','metrics':{'temperature':{'value':12}},'provider_name':'SIG JE 405'}
    async def history(self,imei,mapping,hours): return [{'at':'2026-12-23 01:00:00','metrics':{'temperature':{'value':12}}}]

@pytest.fixture
def setup(tmp_path):
    key=Fernet.generate_key().decode(); box=Fernet(key.encode()); cfg=Settings('sqlite:///'+str(tmp_path/'db.sqlite'),key,data_dir=str(tmp_path),frontend=str(tmp_path/'none'))
    app=create_app(cfg,Provider()); secret=pyotp.random_base32()
    with app.state.DB() as db:
        a=Tenant(name='A'); b=Tenant(name='B'); db.add_all([a,b]); db.flush()
        user=User(email='a@test.local',password=passwords.hash('A sufficiently long password'),tenant_id=a.id,role='customer',totp=box.encrypt(secret.encode()).decode(),change_password=False)
        admin=User(email='admin@test.local',password=passwords.hash('A sufficiently long password'),role='admin',totp=box.encrypt(secret.encode()).decode(),change_password=False)
        va=Vehicle(name='A',imei='111111111111111',tenant_id=a.id); vb=Vehicle(name='B',imei='222222222222222',tenant_id=b.id)
        db.add_all([user,admin,va,vb]); db.flush()
        da=Device(name='Device A',vehicle_id=va.id,token_hash=digest('device-secret'))
        db.add(da); db.commit(); ids=dict(a=a.id,b=b.id,va=va.id,vb=vb.id,da=da.id)
    return app,TestClient(app),secret,ids

def login(c,secret,email='a@test.local'):
    r=c.post('/api/auth/start',json={'email':email,'password':'A sufficiently long password'}); assert r.status_code==200
    r=c.post('/api/auth/finish',json={'challenge':r.json()['challenge'],'code':pyotp.TOTP(secret).now()}); assert r.status_code==200,r.text
    c.headers['X-CSRF-Token']=r.json()['csrf']

def test_login_requires_both_factors(setup):
    app,c,secret,ids=setup
    assert c.get('/api/vehicles').status_code==401
    r=c.post('/api/auth/start',json={'email':'a@test.local','password':'A sufficiently long password'})
    assert r.json()['stage']=='verify'
    assert 'secret' not in r.json()
    assert c.get('/api/vehicles').status_code==401
    assert c.post('/api/auth/finish',json={'challenge':r.json()['challenge'],'code':'invalid'}).status_code==401
    assert c.get('/api/vehicles').status_code==401

def test_tenant_isolation_all_read_paths(setup):
    app,c,secret,ids=setup; login(c,secret)
    assert [v['id'] for v in c.get('/api/vehicles').json()]==[ids['va']]
    for suffix in ('latest','history'):
        assert c.get(f"/api/vehicles/{ids['vb']}/{suffix}").status_code==404
        assert c.get(f"/api/vehicles/{ids['va']}/{suffix}").status_code==200
    for endpoint in ('customers','devices','jobs','releases','audit'):
        assert c.get('/api/admin/'+endpoint).status_code==403

def test_csrf_and_origin(setup):
    app,c,secret,ids=setup; login(c,secret,'admin@test.local')
    c.headers.pop('X-CSRF-Token')
    assert c.post('/api/admin/customers',json={'name':'X'}).status_code==403
    assert c.post('/api/auth/start',headers={'Origin':'https://evil.example'},json={'email':'admin@test.local','password':'x'}).status_code==403

def test_reference_does_not_store_raw(setup):
    app,c,secret,ids=setup; login(c,secret)
    c.get(f"/api/vehicles/{ids['va']}/latest"); c.get(f"/api/vehicles/{ids['va']}/history")
    with app.state.DB() as db: assert list(db.scalars(select(Batch)))==[]

def test_device_idempotency_and_conflict(setup):
    app,c,secret,ids=setup; c.headers.update({'X-Goldi-Device-Id':ids['da'],'Authorization':'Bearer device-secret'})
    payload={'event_id':'A:1','uptime_ms':50,'time_valid':False,'metrics':{'v':12}}
    assert c.post('/api/device/batches',json=payload).status_code==200
    assert c.post('/api/device/batches',json=payload).json()['duplicate'] is True
    payload['metrics']['v']=13
    assert c.post('/api/device/batches',json=payload).status_code==409
    with app.state.DB() as db:
        assert not list(db.scalars(select(Batch)))
        assert db.get(CentralEvent,(ids['da'],'A:1')).outcome=='unknown'

def test_device_auth_scope(setup):
    app,c,secret,ids=setup
    assert c.get('/api/device/config').status_code==401
    c.headers.update({'X-Goldi-Device-Id':ids['va'],'Authorization':'Bearer device-secret'})
    assert c.get('/api/device/config').status_code==401

def test_provider_failure_preserves_direct_access(setup):
    from backend.goldi.provider import ProviderError
    app,c,secret,ids=setup;login(c,secret)
    async def unavailable(*a):raise ProviderError('Provider offline')
    app.state.provider.latest=unavailable;app.state.provider.history=unavailable
    for path in ('latest','history'):
        r=c.get(f"/api/vehicles/{ids['va']}/{path}")
        assert r.status_code==200 and r.json()['provider_error'].endswith('Provider offline')

def test_signed_release_and_job_authorization(setup,tmp_path):
    import base64
    from cryptography.hazmat.primitives import serialization,hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from backend.goldi.app import manifest_text
    from hashlib import sha256
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    key=ec.generate_private_key(ec.SECP256R1())
    app.state.settings.ota_public_key=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    image=b'\xe9'+b'\0'*1023;digest=sha256(image).hexdigest()
    signature=base64.b64encode(key.sign(manifest_text('esp32s3-central','1.2.3',len(image),digest),ec.ECDSA(hashes.SHA256()))).decode()
    body={'target':'esp32s3-central','version':'1.2.3','image_b64':base64.b64encode(image).decode(),'signature':signature}
    tampered={**body,'version':'1.2.4'};assert c.post('/api/admin/releases',json=tampered).status_code==422
    r=c.post('/api/admin/releases',json=body);assert r.status_code==200;release=r.json()['id']
    c.headers.update({'X-Goldi-Device-Id':ids['da'],'Authorization':'Bearer device-secret'})
    assert c.get('/api/device/releases/'+release+'/manifest').status_code==404
    r=c.post('/api/admin/jobs',json={'device_id':ids['da'],'kind':'firmware_update','payload':{'release_id':release}});assert r.status_code==200
    r=c.get('/api/device/releases/'+release+'/manifest');assert r.status_code==200 and r.json()['sha256']==digest
    assert c.get('/api/device/releases/'+release+'/image').content==image

def test_enrollment_no_session_before_otp(setup):
    app,c,secret,ids=setup
    with app.state.DB() as db:
        u=db.scalar(select(User).where(User.email=='a@test.local'));u.totp=None;u.change_password=True;db.commit()
    start=c.post('/api/auth/start',json={'email':'a@test.local','password':'A sufficiently long password'}).json()
    assert start['stage']=='enroll' and 'secret' in start
    assert c.get('/api/me').status_code==401
    r=c.post('/api/auth/finish',json={'challenge':start['challenge'],'code':pyotp.TOTP(start['secret']).now(),'new_password':'A new sufficiently long password'})
    assert r.status_code==200 and c.get('/api/me').json()['mfa'] is True
    assert c.post('/api/auth/finish',json={'challenge':start['challenge'],'code':pyotp.TOTP(start['secret']).now()}).status_code==401

def test_expired_job_not_delivered(setup):
    app,c,secret,ids=setup
    with app.state.DB() as db:
        db.add(Job(device_id=ids['da'],kind='module_command',payload={'operation':'output_set'},expires=now()-timedelta(seconds=1)));db.commit()
    c.headers.update({'X-Goldi-Device-Id':ids['da'],'Authorization':'Bearer device-secret'})
    assert c.get('/api/device/jobs').json()==[]

def test_configuration_encrypted_at_rest(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    key='0123456789abcdef'*2
    r=c.put(f"/api/admin/devices/{ids['da']}/config",json={'config':{'victron':[{'name':'Test shunt','mac':'AA:BB:CC:DD:EE:FF','record_type':2,'key':key}]}})
    assert r.status_code==200,r.text
    with app.state.DB() as db:assert key not in db.get(CentralState,ids['da']).desired_config
    c.cookies.clear();c.headers.update({'X-Goldi-Device-Id':ids['da'],'Authorization':'Bearer device-secret'})
    assert c.get('/api/device/config').json()['upgrade_required']
    c.post('/api/device/state',json={'firmware':'0.2.0','capabilities':['config-v2']})
    assert c.get('/api/device/config').json()['config']['victron'][0]['key']==key


def test_bad_password_and_unknown_user_indistinguishable(setup):
    app,c,secret,ids=setup
    a=c.post('/api/auth/start',json={'email':'missing','password':'wrong'})
    b=c.post('/api/auth/start',json={'email':'a@test.local','password':'wrong'})
    assert a.status_code==b.status_code==401 and a.json()==b.json()

def test_elevated_action_requires_recent_mfa(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    from backend.goldi.models import Session
    with app.state.DB() as db:
        for s in db.scalars(select(Session)): s.authenticated=now()-timedelta(minutes=11)
        db.commit()
    assert c.post('/api/admin/devices',json={'vehicle_id':ids['va'],'name':'Device'}).status_code==403

def test_device_revocation_and_rotation(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    c.headers.update({'X-Goldi-Device-Id':ids['da'],'Authorization':'Bearer device-secret'})
    assert c.get('/api/device/config').status_code==200
    assert c.post(f"/api/admin/devices/{ids['da']}/revoke").status_code==200
    assert c.get('/api/device/config').status_code==401
    r=c.post(f"/api/admin/devices/{ids['da']}/rotate");assert r.status_code==200
    c.headers['Authorization']='Bearer '+r.json()['token']
    assert c.get('/api/device/config').status_code==200

def test_sensor_names_are_persistent_and_vehicle_scoped(setup):
    from backend.goldi.provider import DEFAULT_MAPPING,metrics
    app,c,secret,ids=setup;login(c,secret)
    endpoint=f"/api/vehicles/{ids['va']}/sensors"
    r=c.put(endpoint,json={'labels':{'eye.temperature.1':'  Kühlschrank  ','eye.temperature.2':'Innenraum'}})
    assert r.status_code==200
    sensors={s['key']:s for s in r.json()['sensors']}
    assert sensors['eye.temperature.1']['label']=='Kühlschrank'
    assert c.get(endpoint).json()==r.json()
    vehicle=c.get('/api/vehicles').json()[0]
    assert vehicle['sensors']==r.json()['sensors']
    with app.state.DB() as db:
        mapping=db.get(Vehicle,ids['va']).mapping
        assert {k:v for k,v in mapping['eye.temperature.1'].items() if k!='label'}==DEFAULT_MAPPING['eye.temperature.1']
        result=metrics({'io10800':'1080'},mapping)
        assert result['eye.temperature.1']['value']==10.8 and result['eye.temperature.1']['label']=='Kühlschrank'
        assert not db.get(Vehicle,ids['vb']).mapping
    assert 'label' not in DEFAULT_MAPPING['eye.temperature.1']

def test_sensor_names_reject_other_tenants_and_missing_csrf(setup):
    app,c,secret,ids=setup;login(c,secret)
    other=f"/api/vehicles/{ids['vb']}/sensors"
    assert c.get(other).status_code==404
    assert c.put(other,json={'labels':{'eye.temperature.1':'Fremdes Fahrzeug'}}).status_code==404
    c.headers.pop('X-CSRF-Token')
    assert c.put(f"/api/vehicles/{ids['va']}/sensors",json={'labels':{}}).status_code==403

def test_sensor_names_reset_and_validate_atomically(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    endpoint=f"/api/vehicles/{ids['va']}/sensors"
    assert c.put(endpoint,json={'labels':{'eye.temperature.1':'Kühlschrank'}}).status_code==200
    for labels in ({'eye.temperature.1':'A'*81},{'eye.temperature.1':'Verändert','unknown':'Sensor'},{'eye.temperature.1':'Zeile\nZwei'}):
        assert c.put(endpoint,json={'labels':labels}).status_code==422
        assert c.get(endpoint).json()['sensors'][0]['label']=='Kühlschrank'
    r=c.put(endpoint,json={'labels':{'eye.temperature.1':'   '}})
    assert r.status_code==200 and r.json()['sensors'][0]['label']=='Temperatur · EYE 1'
    assert r.json()['sensors'][0]['custom_label']==''

def test_vehicle_configuration_is_atomic_and_tenant_scoped(setup):
    app,c,secret,ids=setup;login(c,secret)
    endpoint=f"/api/vehicles/{ids['va']}/configuration"
    body={'name':'Mein Wohnmobil','source':'gps_reference','labels':{'eye.temperature.1':'Kühlschrank'}}
    r=c.put(endpoint,json=body);assert r.status_code==200
    assert r.json()['name']=='Mein Wohnmobil' and r.json()['sensors'][0]['label']=='Kühlschrank'
    assert r.json()['imei']=='111111111111111'
    assert c.put(f"/api/vehicles/{ids['vb']}/configuration",json=body).status_code==404
    assert c.put(endpoint,json={**body,'source':'direct'}).status_code==403
    assert c.put(endpoint,json={**body,'name':'Nicht speichern','labels':{'unknown':'Falsch'}}).status_code==422
    with app.state.DB() as db:assert db.get(Vehicle,ids['va']).name=='Mein Wohnmobil'
    c.headers.pop('X-CSRF-Token')
    assert c.put(endpoint,json=body).status_code==403

def test_admin_can_configure_source(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    r=c.put(f"/api/vehicles/{ids['va']}/configuration",json={'name':'A','source':'hybrid','labels':{}})
    assert r.status_code==200 and r.json()['source']=='hybrid'

def test_positions_only_query_assigned_vehicles(setup):
    app,c,secret,ids=setup;login(c,secret);seen=[]
    async def positions(imeis):
        seen.extend(imeis)
        return {'111111111111111':{'lat':48.,'lng':9.,'available':True,'valid':False,'at':'2026-12-23 01:00:00'},'222222222222222':{'lat':49.,'lng':10.,'available':True,'valid':True}}
    app.state.provider.locations=positions
    r=c.get('/api/vehicles/positions');assert r.status_code==200
    assert seen==['111111111111111'] and [p['vehicle_id'] for p in r.json()['positions']]==[ids['va']]
    assert r.json()['positions'][0]['location']['valid'] is False

def test_direct_position_and_provider_failure(setup):
    from backend.goldi.provider import ProviderError
    app,c,secret,ids=setup;login(c,secret)
    with app.state.DB() as db:
        v=db.get(Vehicle,ids['va']);v.source='hybrid'
        db.add(Batch(device_id=ids['da'],event_id='direct-pos',payload={'measured_at':'2026-12-22T11:00:00Z','events':[{'position':{'lat':48.1,'lng':9.2,'valid':True}}]}));db.commit()
    async def unavailable(*a):raise ProviderError('Provider offline')
    app.state.provider.locations=unavailable
    r=c.get('/api/vehicles/positions');p=r.json()['positions'][0]
    assert p['location'] is None and p['error']=='Provider offline'  # No fallback to an unselected source.

def test_hybrid_positions_use_measurement_time_not_upload_order(setup):
    app,c,secret,ids=setup;login(c,secret)
    with app.state.DB() as db:
        db.get(Vehicle,ids['va']).source='hybrid'
        for day,lat,received in [(3,48.3,now()),(2,48.2,now()+timedelta(seconds=1))]:
            db.add(Batch(device_id=ids['da'],event_id='pos-'+str(day),received_at=received,payload={'measured_at':f'2026-01-0{day}T12:00:00Z','events':[{'position':{'lat':lat,'lng':9.,'valid':True}}]}))
        db.commit()
    async def positions(*a):return {'111111111111111':{'lat':48.1,'lng':9.,'available':True,'valid':True,'at':'2026-01-01 12:00:00'}}
    app.state.provider.locations=positions
    location=c.get('/api/vehicles/positions').json()['positions'][0]['location']
    assert location['lat']==48.1  # The explicitly selected GPS source wins over direct inputs.
