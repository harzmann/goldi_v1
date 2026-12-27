from test_api import setup,login
from test_centrals import device_client

def test_sd_fault_diagnostics_without_usable_measurement_are_visible_and_scoped(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    assert dev.post('/api/device/state',json={'firmware':'0.4.0','capabilities':['config-v2','sd-index-v2']}).status_code==200
    status={'firmware':'0.4.0','storage_state':'full','storage_medium':'sd','sd_free_bytes':0,'filesystem_total_bytes':32*1024**3,'ram_buffer_records':8,'ram_buffer_bytes':32768,'storage_migration_error':False,'private_debug_token':'must-not-be-exposed'}
    result=dev.post('/api/device/batches',json={'event_id':'sd-full-diagnostics','uptime_ms':1,'time_valid':False,'metrics':{},'status':status})
    assert result.status_code==200,result.text
    own=c.get('/api/centrals').json()[0];assert own['status']['storage_state']=='full' and own['status']['ram_buffer_records']==8
    assert 'sd-index-v2' in own['capabilities'] and 'private_debug_token' not in own['status']
    assert c.get('/api/centrals',params={'vehicle_id':ids['vb']}).json()==[]
    old={'event_id':'migrated-original-batch','uptime_ms':1,'time_valid':False,'metrics':{},'status':{'firmware':'0.3.0','filesystem_total_bytes':8126464}}
    assert dev.post('/api/device/batches',json=old).status_code==200
    replay=dev.post('/api/device/batches',json=old);assert replay.status_code==200
    own=c.get('/api/centrals').json()[0];assert own['status']['firmware']=='0.4.0' and own['status']['storage_state']=='full' and 'sd-index-v2' in own['capabilities']
    assert own['status']['filesystem_total_bytes']==32*1024**3

def test_flash_fallback_diagnostics_survive_historical_sd_replay(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    assert dev.post('/api/device/state',json={'firmware':'0.5.0','capabilities':['config-v2','sd-index-v2','flash-fallback-v1']}).status_code==200
    status={'firmware':'0.5.0','storage_state':'missing_or_unreadable','storage_medium':'sd','flash_available':True,'flash_state':'ready','flash_records':4,'flash_payload_bytes':32768,'flash_payload_limit_bytes':32768,'flash_pending':3,'flash_lost_unconfirmed':2,'flash_history_discarded':5,'flash_transferred':9,'flash_file_budget_bytes':98304,'transaction_budget_bytes':114688,'internal_guard_bytes':32768,'internal_total_bytes':262144,'internal_used_bytes':221184,'internal_reservation_denials':1,'internal_space_busy':False}
    batch={'event_id':'flash-fallback-diagnostics','uptime_ms':1,'time_valid':False,'metrics':{},'status':status}
    assert dev.post('/api/device/batches',json=batch).status_code==200
    for version in ('0.3.0','0.4.0'):
        old={'event_id':'historical-'+version,'uptime_ms':1,'time_valid':False,'metrics':{},'status':{'firmware':version,'storage_state':'ready'}}
        if version=='0.4.0':old['status']['storage_medium']='sd'
        assert dev.post('/api/device/batches',json=old).status_code==200
        assert dev.post('/api/device/batches',json=old).status_code==200
    own=c.get('/api/centrals').json()[0]
    assert 'flash-fallback-v1' in own['capabilities']
    for key,value in status.items():
        assert own['status'][key]==value,(key,own['status'])
    assert c.get('/api/centrals',params={'vehicle_id':ids['vb']}).json()==[]
