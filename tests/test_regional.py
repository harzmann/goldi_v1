from datetime import datetime
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from test_api import setup,login
from backend.goldi.models import *
from backend.goldi.regional import local_to_utc,RegionalInput,DEFAULT

@pytest.mark.parametrize('local,expected', [('2026-01-15T13:00',datetime(2026,1,15,12)),('2026-07-15T14:00',datetime(2026,7,15,12))])
def test_berlin_winter_and_summer(local,expected):assert local_to_utc(local,'Europe/Berlin')==expected

def test_dst_gap_and_repeated_hour_are_explicit():
    with pytest.raises(HTTPException,match='existiert'):local_to_utc('2026-03-29T02:30','Europe/Berlin')
    with pytest.raises(HTTPException,match='zweimal'):local_to_utc('2026-10-25T02:30','Europe/Berlin')
    assert local_to_utc('2026-10-25T02:30','Europe/Berlin',0)==datetime(2026,10,25,0,30)
    assert local_to_utc('2026-10-25T02:30','Europe/Berlin',1)==datetime(2026,10,25,1,30)
    assert local_to_utc('2026-01-15T13:00','Europe/Berlin',1)==datetime(2026,1,15,12)

def test_customer_region_defaults_and_atomic_crm_validation(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    vehicle=next(v for v in c.get('/api/vehicles').json() if v['id']==ids['va']);assert vehicle['regional']==DEFAULT
    path='/api/admin/customers/'+ids['a']
    result=c.put(path,json={'name':'A','regional':{'country':'US'}});assert result.status_code==200,result.text
    region=next(v for v in c.get('/api/vehicles').json() if v['id']==ids['va'])['regional'];assert region=={'country':'US','locale':'en-US','timezone':'America/New_York'}
    for bad in ({'country':'XX'},{'timezone':'Europe/NoSuchZone'},{'locale':'arbitrary'}):assert c.put(path,json={'name':'Changed','regional':bad}).status_code==422
    with app.state.DB() as db:assert db.get(Tenant,ids['a']).name=='A'
    assert next(v for v in c.get('/api/vehicles').json() if v['id']==ids['vb'])['regional']==DEFAULT
    assert c.put(path,json={'name':'A'}).status_code==200
    assert next(v for v in c.get('/api/vehicles').json() if v['id']==ids['va'])['regional']==region
    assert c.put(path,json={'name':'A','regional':None}).status_code==200
    assert next(v for v in c.get('/api/vehicles').json() if v['id']==ids['va'])['regional']==DEFAULT

def test_tracking_local_range_scoped_to_customer_timezone(setup):
    app,c,secret,ids=setup;login(c,secret)
    assert c.get('/api/me').json()['regional']==DEFAULT
    path=f"/api/vehicles/{ids['va']}/tracking-range";body={'start':'2026-10-25T02:30','end':'2026-10-25T03:30'}
    assert c.post(path,json=body).status_code==422
    result=c.post(path,json={**body,'start_fold':1});assert result.status_code==200,result.text
    assert result.json()=={'start':'2026-10-25T01:30:00Z','end':'2026-10-25T02:30:59Z'}
    assert c.post(path,json={'start':'2026-03-29T02:30','end':'2026-03-29T03:30'}).status_code==422
    assert c.post(f"/api/vehicles/{ids['vb']}/tracking-range",json=body).status_code==404
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'A','regional':{'country':'US'}}).status_code==403
    assert c.post(path,json={**body,'timezone':'UTC'}).status_code==422
    c.headers.pop('X-CSRF-Token');assert c.post(path,json=body).status_code==403

def test_vin_manual_configuration_preserves_other_vehicle_settings(setup):
    app,c,secret,ids=setup;login(c,secret)
    with app.state.DB() as db:db.add(VehiclePresentation(vehicle_id=ids['va'],settings={'marker_ids':['own']}));db.commit()
    path=f"/api/vehicles/{ids['va']}/configuration";body={'name':'A','source':'gps_reference','labels':{},'vin':' wdb12345678901234 '}
    result=c.put(path,json=body);assert result.status_code==200,result.text
    assert result.json()['vin']=='WDB12345678901234'
    with app.state.DB() as db:assert db.get(VehiclePresentation,ids['va']).settings['marker_ids']==['own']
    assert c.put(path,json={**body,'vin':'bad <script>'}).status_code==422
    assert c.put(f"/api/vehicles/{ids['vb']}/configuration",json=body).status_code==404
    assert c.put(path,json={**body,'vin':''}).json()['vin'] is None
