from test_api import setup,login
from backend.goldi.models import Vehicle,Tenant,VehicleQuota
from sqlalchemy import select

def test_vehicle_creation_and_customer_quota(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    customers=c.get('/api/admin/customers').json();a=next(row for row in customers if row['id']==ids['a'])
    assert a['vehicle_count']==1 and a['vehicle_limit'] is None
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'A','vehicle_limit':2}).status_code==200
    body={'tenant_id':ids['a'],'name':'New','imei':'333333333333333','source':'direct'}
    result=c.post('/api/admin/vehicles',json=body);assert result.status_code==200,result.text
    assert c.post('/api/admin/vehicles',json={**body,'imei':'444444444444444'}).status_code==409
    a=next(row for row in c.get('/api/admin/customers').json() if row['id']==ids['a'])
    assert a['vehicle_count']==2 and a['vehicle_limit']==2
    # Other customer remains independent and unlimited.
    assert c.post('/api/admin/vehicles',json={**body,'tenant_id':ids['b'],'imei':'555555555555555'}).status_code==200
    # Lowering the quota never deletes or hides existing vehicles.
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'A','vehicle_limit':0}).status_code==200
    assert c.post('/api/admin/vehicles',json={**body,'imei':'666666666666666'}).status_code==409
    with app.state.DB() as db:assert len(list(db.scalars(select(Vehicle).where(Vehicle.tenant_id==ids['a']))))==2
    # Omitted field preserves existing quota; explicit null removes it.
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'Renamed'}).status_code==200
    assert c.post('/api/admin/vehicles',json={**body,'imei':'666666666666666'}).status_code==409
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'Renamed','vehicle_limit':None}).status_code==200
    assert c.post('/api/admin/vehicles',json={**body,'imei':'666666666666666'}).status_code==200
    assert c.post('/api/admin/vehicles',json={**body,'imei':'666666666666666'}).status_code==409

def test_customer_limit_validation_is_atomic(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    for bad in (-1,100001,1.5,True,'3'):
        assert c.put('/api/admin/customers/'+ids['a'],json={'name':'Changed','vehicle_limit':bad}).status_code==422
        assert c.post('/api/admin/customers',json={'name':'Bad','vehicle_limit':bad}).status_code==422
    with app.state.DB() as db:assert db.get(Tenant,ids['a']).name=='A'
    result=c.post('/api/admin/customers',json={'name':'New customer','vehicle_limit':1});assert result.status_code==200
    with app.state.DB() as db:assert db.get(VehicleQuota,result.json()['id']).vehicle_limit==1
    assert c.post('/api/admin/vehicles',json={'tenant_id':'missing','name':'New','imei':'333333333333333'}).status_code==404

def test_customer_cannot_change_limits_or_use_admin_vehicle_creation(setup):
    app,c,secret,ids=setup;login(c,secret)
    assert c.get('/api/admin/customers').status_code==403
    assert c.put('/api/admin/customers/'+ids['a'],json={'name':'A','vehicle_limit':999}).status_code==403
    assert c.post('/api/admin/vehicles',json={'tenant_id':ids['a'],'name':'New','imei':'333333333333333'}).status_code==403
    c.headers.pop('X-CSRF-Token')
    assert c.post('/api/admin/vehicles',json={'tenant_id':ids['a'],'name':'New','imei':'333333333333333'}).status_code==403

def test_customer_creates_only_own_vehicle_with_shared_quota(setup):
    app,c,secret,ids=setup
    with app.state.DB() as db:db.add(VehicleQuota(tenant_id=ids['a'],vehicle_limit=2));db.commit()
    login(c,secret)
    assert c.get('/api/customer/vehicle-quota').json()=={'vehicle_count':1,'vehicle_limit':2,'remaining':1,'can_create':True}
    result=c.post('/api/vehicles',json={'name':' Mein Camper ','imei':'333333333333333'});assert result.status_code==200,result.text
    identifier=result.json()['id']
    with app.state.DB() as db:
        v=db.get(Vehicle,identifier);assert v.tenant_id==ids['a'] and v.source=='direct' and v.name=='Mein Camper'
    assert {v['id'] for v in c.get('/api/vehicles').json()}=={identifier,ids['va']}
    assert c.get('/api/customer/vehicle-quota').json()['can_create'] is False
    assert c.post('/api/vehicles',json={'name':'Too many','imei':'444444444444444'}).status_code==409
    # Registering an IMEI never grants access to the shared provider account.
    async def forbidden(*args):raise AssertionError('Customer vehicle accessed shared provider')
    app.state.provider.latest=forbidden;app.state.provider.history=forbidden
    assert c.get(f'/api/vehicles/{identifier}/latest').json()['provider'] is None
    assert c.get(f'/api/vehicles/{identifier}/history').json()['provider']==[]
    assert c.put(f'/api/vehicles/{identifier}/configuration',json={'name':'Camper','source':'gps_reference','labels':{}}).status_code==403

def test_customer_creation_cannot_select_tenant_source_or_limits(setup):
    app,c,secret,ids=setup;login(c,secret)
    body={'name':'New','imei':'333333333333333'}
    for extra in ({'tenant_id':ids['b']},{'source':'gps_reference'},{'source':'hybrid'},{'vehicle_limit':999},{'mapping':{}}):
        assert c.post('/api/vehicles',json={**body,**extra}).status_code==422
    assert c.post('/api/vehicles',json={**body,'imei':'222222222222222'}).status_code==409
    for invalid in ({**body,'imei':'123'},{**body,'name':'   '},{**body,'name':'Name\nOther'}):assert c.post('/api/vehicles',json=invalid).status_code==422
    c.headers.pop('X-CSRF-Token');assert c.post('/api/vehicles',json=body).status_code==403
    c.cookies.clear();assert c.post('/api/vehicles',json=body).status_code==401
    assert c.get('/api/customer/vehicle-quota').status_code==401

def test_customer_zero_and_unlimited_quota(setup):
    app,c,secret,ids=setup
    with app.state.DB() as db:db.add(VehicleQuota(tenant_id=ids['a'],vehicle_limit=0));db.commit()
    login(c,secret)
    assert c.get('/api/customer/vehicle-quota').json()['remaining']==0
    assert c.post('/api/vehicles',json={'name':'Blocked','imei':'333333333333333'}).status_code==409
    with app.state.DB() as db:db.get(VehicleQuota,ids['a']).vehicle_limit=None;db.commit()
    for imei in ('333333333333333','444444444444444'):assert c.post('/api/vehicles',json={'name':'Allowed','imei':imei}).status_code==200
    assert c.get('/api/customer/vehicle-quota').json()=={'vehicle_count':3,'vehicle_limit':None,'remaining':None,'can_create':True}
