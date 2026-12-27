import json
from test_api import setup,login
from test_centrals import device_client
from backend.goldi.models import CentralConfigChange

def prepare(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    dev.post('/api/device/state',json={'firmware':'0.3.0','capabilities':['config-v2','bthome-v2','config-sync-v1','ring-history-v1']})
    return app,c,ids,dev,'/api/centrals/'+ids['da']+'/configuration'

def configuration(interval=60):
    return {'version':2,'sample_interval_s':interval,'devices':[{'id':'shunt','template':'victron-shunt','name':'Shunt','mac':'AA:BB:CC:DD:EE:01','key':'ab'*16}]}

def test_offline_change_idempotency_masking_and_interval(setup):
    app,c,ids,dev,path=prepare(setup);base=dev.get('/api/device/config').json()['revision']
    body={'change_id':'offline-1','base_revision':base,'config':configuration(120)}
    r=dev.post('/api/device/config-sync',json=body);assert r.status_code==200,r.text
    result=r.json();assert result['state']=='applied' and result['config']['sample_interval_s']==120
    assert dev.post('/api/device/config-sync',json=body).json()==result
    changed={**body,'config':configuration(30)};assert dev.post('/api/device/config-sync',json=changed).status_code==409
    shown=c.get(path).json();assert shown['sample_interval_s']==120 and 'ab'*16 not in json.dumps(shown)
    assert shown['applied_revision']<shown['revision']
    assert dev.post('/api/device/state',json={'firmware':'0.3.0','capabilities':['config-v2'],'applied_revision':result['revision'],'sample_interval_s':120}).status_code==200
    assert c.get(path).json()['applied_revision']==result['revision']

def test_conflict_requires_explicit_choice_and_revision_guard(setup):
    app,c,ids,dev,path=prepare(setup);base=dev.get('/api/device/config').json()['revision']
    assert c.put(path,json=configuration(30)).status_code==200
    body={'change_id':'local-change','base_revision':base,'config':configuration(120)}
    assert dev.post('/api/device/config-sync',json=body).json()['state']=='conflict'
    shown=c.get(path).json();assert shown['sample_interval_s']==30 and shown['local_conflict']['configuration']['sample_interval_s']==120
    assert 'ab'*16 not in json.dumps(shown)
    resolution={'change_id':'local-change','choice':'local','expected_revision':base}
    assert c.post(path+'/resolve',json=resolution).status_code==409
    resolution['expected_revision']=shown['revision'];assert c.post(path+'/resolve',json=resolution).status_code==200
    applied=dev.post('/api/device/config-sync',json=body).json();assert applied['state']=='applied' and applied['config']['sample_interval_s']==120
    assert c.get(path).json()['local_conflict'] is None
    with app.state.DB() as db:
        row=db.get(CentralConfigChange,(ids['da'],'local-change'));assert 'ab'*16 not in row.sealed

def test_choose_portal_and_disabled_devices_round_trip(setup):
    app,c,ids,dev,path=prepare(setup);base=dev.get('/api/device/config').json()['revision'];portal=configuration(20);portal['devices'][0]['enabled']=False
    assert c.put(path,json=portal).status_code==200
    assert dev.get('/api/device/config').json()['config']['victron'][0]['enabled'] is False
    body={'change_id':'local','base_revision':base,'config':configuration(300)}
    assert dev.post('/api/device/config-sync',json=body).json()['state']=='conflict'
    current=c.get(path).json()
    assert c.post(path+'/resolve',json={'change_id':'local','choice':'portal','expected_revision':current['revision']}).status_code==200
    result=dev.post('/api/device/config-sync',json=body).json();assert result['config']['sample_interval_s']==20 and result['config']['victron'][0]['enabled'] is False

def test_sync_scope_invalid_interval_and_csrf(setup):
    app,c,ids,dev,path=prepare(setup);body={'change_id':'local','base_revision':1,'config':configuration()}
    body['config']['sample_interval_s']=1;assert dev.post('/api/device/config-sync',json=body).status_code==422
    body['config']['sample_interval_s']=60;body['base_revision']=9999;assert dev.post('/api/device/config-sync',json=body).status_code==422
    assert c.post('/api/device/config-sync',json=body).status_code==401
    assert c.post('/api/centrals/foreign/configuration/resolve',json={'change_id':'local','choice':'portal','expected_revision':1}).status_code==404
    c.headers.pop('X-CSRF-Token');assert c.post(path+'/resolve',json={'change_id':'local','choice':'portal','expected_revision':1}).status_code==403

def test_local_change_counts_as_real_device_contact(setup):
    app,c,secret,ids=setup;login(c,secret);assert c.get('/api/centrals').json()[0]['can_delete']
    dev=device_client(app,ids['da']);body={'change_id':'first-contact','base_revision':1,'config':configuration()}
    assert dev.post('/api/device/config-sync',json=body).status_code==200
    assert not c.get('/api/centrals').json()[0]['can_delete']
    assert c.delete('/api/centrals/'+ids['da']).status_code==409
