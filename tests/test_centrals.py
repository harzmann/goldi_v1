from datetime import timedelta
import json
from sqlalchemy import select
from fastapi.testclient import TestClient
from test_api import setup,login
from backend.goldi.models import *
from backend.goldi import centrals,retention

def device_client(app,identifier,token='device-secret'):
    c=TestClient(app);c.headers.update({'X-Goldi-Device-Id':identifier,'Authorization':'Bearer '+token});return c

def test_reserve_switch_scope_archive_delete(setup):
    app,c,secret,ids=setup;login(c,secret)
    rows=c.get('/api/centrals').json();assert len(rows)==1 and rows[0]['state']=='active'
    body={'vehicle_id':ids['va'],'name':'Reserve'}
    assert c.post('/api/centrals',json=body).status_code==409
    new=c.post('/api/centrals',json={**body,'acknowledge_additional':True}).json();assert new['state']=='inactive'
    assert c.put('/api/centrals/'+new['id']+'/state',json={'state':'active'}).status_code==200
    assert sum(r['state']=='active' for r in c.get('/api/centrals').json())==1
    assert c.post('/api/centrals',json={**body,'vehicle_id':ids['vb']}).status_code==404
    reserve=device_client(app,new['id'],new['token']);assert reserve.get('/api/device/config').status_code==200
    assert c.delete('/api/centrals/'+new['id']).status_code==409
    assert c.put('/api/centrals/'+new['id']+'/state',json={'state':'archived'}).status_code==200
    assert all(r['state']!='active' for r in c.get('/api/centrals').json())
    unused=c.post('/api/centrals',json={**body,'acknowledge_additional':True}).json()
    assert c.delete('/api/centrals/'+unused['id']).status_code==200
    assert device_client(app,unused['id'],unused['token']).get('/api/device/config').status_code==401
    c.headers.pop('X-CSRF-Token');assert c.put('/api/centrals/'+new['id']+'/state',json={'state':'inactive'}).status_code==403

def test_activation_intervals_dispositions_and_unknown(setup,monkeypatch):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals')
    reserve=c.post('/api/centrals',json={'vehicle_id':ids['va'],'name':'B','acknowledge_additional':True}).json()
    base=now()-timedelta(hours=1)
    monkeypatch.setattr(centrals,'now',lambda:base+timedelta(minutes=20))
    c.put('/api/centrals/'+reserve['id']+'/state',json={'state':'active'})
    monkeypatch.setattr(centrals,'now',lambda:base+timedelta(minutes=40))
    c.put('/api/centrals/'+ids['da']+'/state',json={'state':'active'})
    monkeypatch.setattr(centrals,'now',now)
    dev=device_client(app,ids['da'])
    for minute,outcome in [(10,'accepted'),(30,'discarded'),(50,'accepted')]:
        value={'event_id':str(minute),'uptime_ms':1,'time_valid':True,'measured_at':(base+timedelta(minutes=minute)).isoformat()+'Z','metrics':{'temperature':12}}
        r=dev.post('/api/device/batches',json=value);assert r.status_code==200,r.text
        assert r.json()['outcome']==outcome and r.json()['ack']==str(minute)
        assert dev.post('/api/device/batches',json=value).json()['duplicate']
        assert dev.post('/api/device/batches',json={**value,'metrics':{}}).status_code==409
    value={'event_id':'no-clock','uptime_ms':1,'time_valid':False,'metrics':{'temperature':14}}
    assert dev.post('/api/device/batches',json=value).json()['outcome']=='unknown'
    assert c.get('/api/centrals/'+ids['da']+'/unresolved').json()[0]['event_id']=='no-clock'
    with app.state.DB() as db:assert len(list(db.scalars(select(Batch))))==2
    retention.housekeeping(app.state.DB,now()+timedelta(days=366))
    with app.state.DB() as db:assert not list(db.scalars(select(CentralEvent)))

def test_variable_templates_masked_keys_and_revision(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');path='/api/centrals/'+ids['da']+'/configuration'
    rows=[{'id':str(i),'template':'victron-shunt','name':'Shunt '+str(i),'mac':f'AA:BB:CC:DD:EE:{i:02X}','key':'1'*32} for i in range(6)]
    r=c.put(path,json={'version':2,'devices':rows});assert r.status_code==200,r.text
    data=c.get(path).json();assert len(data['devices'])==6 and '1'*32 not in json.dumps(data)
    assert all(row['has_key'] and 'key' not in row for row in data['devices'])
    without_keys=[{k:v for k,v in row.items() if k!='key'} for row in rows]
    assert c.put(path,json={'version':2,'devices':without_keys}).status_code==200
    dev=device_client(app,ids['da']);assert dev.get('/api/device/config').json()['upgrade_required']
    report={'firmware':'0.2.0','capabilities':['config-v2','bthome-v2','settings-backup-v1']}
    assert dev.post('/api/device/state',json=report).status_code==200
    wire=dev.get('/api/device/config').json();assert len(wire['config']['victron'])==6
    assert dev.post('/api/device/state',json={**report,'applied_revision':wire['revision']}).status_code==200
    assert c.get(path).json()['applied_revision']==wire['revision']
    assert c.put(path,json={'devices':[{'id':'x','template':'goldi-module','name':'Future','mac':'AA:BB:CC:DD:EE:FF'}]}).status_code==422

def test_actual_backup_export_import_restore_idempotency(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    assert c.post('/api/centrals/'+ids['da']+'/maintenance',json={'kind':'settings_backup','request_id':'before-update'}).status_code==409
    dev.post('/api/device/state',json={'firmware':'0.2.0','capabilities':['config-v2','settings-backup-v1','bthome-v2']})
    portable={'version':1,'wifi':{'ssid':'test-hotspot','password':'test-wifi-pass'},'local':{'hostname':'camper'},'sensors':{'version':2,'devices':[]}}
    for i in range(6):
        body={'kind':'settings_backup','request_id':'backup:'+str(i)}
        job=c.post('/api/centrals/'+ids['da']+'/maintenance',json=body).json();assert job['id']==c.post('/api/centrals/'+ids['da']+'/maintenance',json=body).json()['id']
        assert c.get('/api/central-backups').json()==[] if i==0 else True
        assert any(j['id']==job['id'] for j in dev.get('/api/device/jobs').json())
        result={'state':'applied','result':{'settings':portable,'firmware':'0.2.0'}}
        r=dev.post('/api/device/jobs/'+job['id']+'/result',json=result);assert r.status_code==200,r.text
        assert dev.post('/api/device/jobs/'+job['id']+'/result',json=result).status_code==200
    rows=c.get('/api/central-backups').json();assert len(rows)==5
    export=c.post('/api/central-backups/'+rows[0]['id']+'/export',json={'password':'sufficiently-long-passphrase'}).json()
    assert 'test-wifi-pass' not in json.dumps(export)
    assert c.post('/api/central-backups/import',json={'file':export,'password':'sufficiently-long-passphrase'}).status_code==200
    assert c.post('/api/central-backups/import',json={'file':export,'password':'wrong-password-long'}).status_code==422
    reserve=c.post('/api/centrals',json={'vehicle_id':ids['va'],'name':'Replacement','acknowledge_additional':True}).json();target=device_client(app,reserve['id'],reserve['token'])
    target.post('/api/device/state',json={'firmware':'0.2.0','capabilities':['config-v2','settings-backup-v1']})
    restore=c.post('/api/centrals/'+reserve['id']+'/maintenance',json={'kind':'settings_restore','request_id':'restore:1','backup_id':rows[0]['id']}).json()
    assert target.get('/api/device/config').json()['pending_restore']
    delivered=target.get('/api/device/jobs').json()[0];assert delivered['payload']['settings']['wifi']['ssid']=='test-hotspot'
    assert 'device_token' not in json.dumps(delivered['payload']['settings'])
    revision=delivered['payload']['revision'];assert target.post('/api/device/jobs/'+restore['id']+'/result',json={'state':'applied','result':{'revision':revision}}).status_code==200
    assert target.get('/api/device/config').json()['revision']==revision
    assert next(r for r in c.get('/api/centrals').json() if r['id']==reserve['id'])['state']=='inactive'
    failed=c.post('/api/centrals/'+reserve['id']+'/maintenance',json={'kind':'settings_restore','request_id':'restore:2','backup_id':rows[0]['id']}).json()
    target.get('/api/device/jobs')
    with app.state.DB() as db:
        db.get(Job,failed['id']).expires=now()-timedelta(seconds=1);db.commit()
    assert target.get('/api/device/jobs').json()[0]['id']==failed['id']
    assert next(j for j in c.get('/api/central-jobs').json() if j['id']==failed['id'])['state']=='unknown'
    assert target.get('/api/device/config').json()['pending_restore']
    assert target.post('/api/device/jobs/'+failed['id']+'/result',json={'state':'failed','result':{'detail':'rollback'}}).status_code==200
    after=target.get('/api/device/config').json();assert after['revision']>revision and not after.get('pending_restore')
    with app.state.DB() as db:
        assert 'test-wifi-pass' not in ''.join(row.sealed for row in db.scalars(select(SettingsBackup)))
        assert all('test-wifi-pass' not in json.dumps(j.result) for j in db.scalars(select(Job)))

def test_sensor_receive_time_and_expired_metadata(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    payload={'event_id':'source-time','uptime_ms':1,'time_valid':True,'measured_at':now().isoformat()+'Z','metrics':{
        'fresh':{'temperature_c':15,'received_at':(now()-timedelta(minutes=1)).isoformat()+'Z'},
        'old':{'temperature_c':12,'received_at':(now()-timedelta(days=400)).isoformat()+'Z'}}}
    assert dev.post('/api/device/batches',json=payload).json()['outcome']=='accepted'
    with app.state.DB() as db:assert set(db.scalar(select(Batch)).payload['metrics'])=={'fresh'}
    payload['event_id']='bad-source-time';payload['metrics']['fresh']['received_at']='not-a-time'
    assert dev.post('/api/device/batches',json=payload).json()['outcome']=='unknown'
    assert c.get('/api/centrals/'+ids['da']+'/unresolved').json()[0]['event_id']=='bad-source-time'
    dev.post('/api/device/state',json={'firmware':'0.2.0','capabilities':['settings-backup-v1']})
    job=c.post('/api/centrals/'+ids['da']+'/maintenance',json={'kind':'settings_backup','request_id':'old-job'}).json()
    with app.state.DB() as db:
        db.get(Job,job['id']).expires=now()-timedelta(days=400);db.commit()
    retention.housekeeping(app.state.DB,now())
    with app.state.DB() as db:assert not db.get(CentralJobRequest,(ids['da'],'old-job'))


def test_backup_cross_customer_and_restore_failure(setup):
    from backend.goldi.central_backups import snapshot,export_file
    from cryptography.fernet import Fernet
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    dev.post('/api/device/state',json={'firmware':'0.2.0','capabilities':['config-v2','settings-backup-v1']})
    with app.state.DB() as db:
        foreign=Device(name='Foreign',vehicle_id=ids['vb'],token_hash='foreign');db.add(foreign);db.flush();centrals.ensure_vehicle(db,ids['vb'])
        job=Job(device_id=foreign.id,kind='settings_backup',payload={},expires=now()+timedelta(days=1));db.add(job);db.flush()
        settings={'wifi':{'ssid':'foreign','password':'private-sensor-key'},'sensors':{}}
        row=snapshot(db,foreign,job,{'firmware':'0.2.0','settings':settings},Fernet(app.state.settings.secret.encode()))
        backup_id=row.id;file=export_file(row,'long-enough-export-password');db.commit()
    assert not c.get('/api/central-backups').json()
    assert c.post('/api/central-backups/'+backup_id+'/export',json={'password':'long-enough-export-password'}).status_code==404
    assert c.post('/api/central-backups/import',json={'password':'long-enough-export-password','file':file}).status_code==422
    assert c.post('/api/centrals/'+ids['da']+'/maintenance',json={'kind':'settings_restore','backup_id':backup_id,'request_id':'foreign'}).status_code==404
    # Validation must not echo submitted credentials.
    result=c.put('/api/centrals/'+ids['da']+'/configuration',json={'devices':[{'id':'x','template':'victron-shunt','name':'x','mac':'AA:BB:CC:DD:EE:FF','key':'secret-not-hex'}]})
    assert result.status_code==422 and 'secret-not-hex' not in result.text



def test_retention_uses_original_sensor_time_for_cached_metrics(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    assert c.put('/api/centrals/'+ids['da']+'/configuration',json={'devices':[{'id':'old','template':'teltonika-eye','name':'Old','mac':'AA:BB:CC:DD:EE:01'},{'id':'fresh','template':'teltonika-eye','name':'Fresh','mac':'AA:BB:CC:DD:EE:02'}]}).status_code==200
    old=(now()-timedelta(days=2)).isoformat()+'Z';fresh=now().isoformat()+'Z'
    value={'event_id':'cached-point','uptime_ms':1,'time_valid':True,'measured_at':fresh,'metrics':{'eye:old':{'temperature_c':12,'received_at':old},'eye:fresh':{'temperature_c':13,'received_at':fresh}}}
    assert dev.post('/api/device/batches',json=value).json()['outcome']=='accepted'
    with app.state.DB() as db:
        retention.save_rules(db,'vehicle',ids['va'],{'sensor_days':1});db.commit()
    history=c.get('/api/vehicles/'+ids['va']+'/history').json()['direct']
    assert set(history[0]['payload']['metrics'])=={'eye:fresh'}
    retention.housekeeping(app.state.DB,now())
    with app.state.DB() as db:assert set(db.scalar(select(Batch)).payload['metrics'])=={'eye:fresh'}
