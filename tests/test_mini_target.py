"""Prevent central/Mini image mixups at every OTA transport entry point."""
import base64
from datetime import timedelta
from hashlib import sha256
import pytest
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import ec
from test_api import setup,login
from test_centrals import device_client
from backend.goldi.app import manifest_text
from backend.goldi.models import Release,Job,now

def signed_upload(app,client,target,size=1024):
    key=ec.generate_private_key(ec.SECP256R1())
    app.state.settings.ota_public_key=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    image=b'\xe9'+b'\0'*(size-1);digest=sha256(image).hexdigest()
    signature=base64.b64encode(key.sign(manifest_text(target,'test-1',size,digest),ec.ECDSA(hashes.SHA256()))).decode()
    return client.post('/api/admin/releases',json={'target':target,'version':'test-1','image_b64':base64.b64encode(image).decode(),'signature':signature})

@pytest.mark.parametrize('mini',[False,True])
def test_target_filter_on_jobs_manifest_and_download(setup,mini):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local');c.get('/api/centrals');dev=device_client(app,ids['da'])
    caps=['config-v2','mini-b5-v1'] if mini else ['config-v2']
    assert dev.post('/api/device/state',json={'firmware':'test-1','capabilities':caps}).status_code==200
    target='esp32s3-mini' if mini else 'esp32s3-central';other='esp32s3-central' if mini else 'esp32s3-mini'
    own=signed_upload(app,c,target);wrong=signed_upload(app,c,other);assert own.status_code==wrong.status_code==200
    own=own.json()['id'];wrong=wrong.json()['id']
    assert c.get('/api/centrals').json()[0]['firmware_target']==target
    assert {r['target'] for r in c.get('/api/central-releases').json()}=={target,other}
    base='/api/centrals/'+ids['da']+'/maintenance'
    assert c.post(base,json={'kind':'firmware_update','request_id':'wrong','release_id':wrong}).status_code==422
    assert c.post('/api/admin/jobs',json={'device_id':ids['da'],'kind':'firmware_update','payload':{'release_id':wrong}}).status_code==422
    assert c.post(base,json={'kind':'firmware_update','request_id':'right','release_id':own}).status_code==200
    # Even an old or incorrectly inserted job cannot authorize the other target.
    with app.state.DB() as db:
        db.add(Job(device_id=ids['da'],kind='firmware_update',payload={'release_id':wrong},expires=now()+timedelta(hours=1)));db.commit()
    delivered=dev.get('/api/device/jobs').json();assert all(j['payload']['release_id']!=wrong for j in delivered)
    assert dev.get('/api/device/releases/'+own+'/manifest').json()['target']==target
    assert dev.get('/api/device/releases/'+own+'/image').status_code==200
    assert dev.get('/api/device/releases/'+wrong+'/manifest').status_code==404
    assert dev.get('/api/device/releases/'+wrong+'/image').status_code==404

def test_mini_upload_respects_smaller_slot(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    assert signed_upload(app,c,'esp32s3-mini',0x1c0000).status_code==200
    assert signed_upload(app,c,'esp32s3-mini',0x1c0001).status_code==422
    assert signed_upload(app,c,'esp32s3-central',0x1c0001).status_code==200

def test_mini_target_survives_first_batch_after_version_change(setup):
    app,c,secret,ids=setup;login(c,secret);c.get('/api/centrals');dev=device_client(app,ids['da'])
    assert dev.post('/api/device/state',json={'firmware':'before','capabilities':['config-v2','mini-b5-v1']}).status_code==200
    result=dev.post('/api/device/batches',json={'event_id':'new-version','uptime_ms':1,'time_valid':False,'metrics':{},'status':{'firmware':'after'}})
    assert result.status_code==200,result.text
    row=c.get('/api/centrals').json()[0];assert row['firmware_target']=='esp32s3-mini' and row['capabilities']==['mini-b5-v1']
