import time
from datetime import timedelta
import pytest,pyotp
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from test_api import setup,login
from backend.goldi.models import *
from backend.goldi.security import digest,password_ok,passwords
from backend.goldi.retention import housekeeping,save_rules

def test_sensor_discovery_and_personal_dashboard(setup):
    app,c,secret,ids=setup;login(c,secret)
    async def latest(*args):return {'at':now().isoformat()+'Z','metrics':{'eye.temperature.1':{'value':0,'unit':'°C','quality':'valid'},'eye.temperature.2':{'value':None,'unit':'°C','quality':'unavailable'}}}
    app.state.provider.latest=latest;path=f"/api/vehicles/{ids['va']}"
    data=c.get(path+'/latest').json()['dashboard'];assert 'sensor:gps:eye.temperature.1' not in data['widgets'] and any(s['id']=='sensor:gps:eye.temperature.1' for s in data['sensors'])
    assert 'sensor:gps:eye.temperature.2' not in data['widgets'] and not data['automatic']
    response=c.put(path+'/dashboard',json={'widgets':['history','sensor:gps:eye.temperature.1']});assert response.status_code==200
    assert c.get(path+'/dashboard').json()['widgets']==['history','sensor:gps:eye.temperature.1']
    # A missing current reading remains known after it has genuinely been observed.
    async def missing(*args):return {'at':now().isoformat()+'Z','metrics':{'eye.temperature.1':{'value':None,'unit':'°C','quality':'unavailable'}}}
    app.state.provider.latest=missing;data=c.get(path+'/latest').json()['dashboard']
    assert next(s for s in data['sensors'] if s['id']=='sensor:gps:eye.temperature.1')['observed']
    with app.state.DB() as db:
        admin=db.scalar(select(User).where(User.role=='admin'));assert db.get(DashboardPreference,(admin.id,ids['va'])) is None
    for body in ({'widgets':['map','map']},{'widgets':['unknown']},{'widgets':['map'],'user_id':'other'}):assert c.put(path+'/dashboard',json=body).status_code==422
    for method in ('get','put','delete'):
        kwargs={'json':{'widgets':['map']}} if method=='put' else {}
        assert getattr(c,method)(f"/api/vehicles/{ids['vb']}/dashboard",**kwargs).status_code==404
    assert not c.delete(path+'/dashboard').json()['automatic']
    c.headers.pop('X-CSRF-Token');assert c.put(path+'/dashboard',json={'widgets':[]}).status_code==403

def test_sensor_metadata_expires_with_sensor_retention(setup):
    app,c,secret,ids=setup
    with app.state.DB() as db:
        save_rules(db,'vehicle',ids['va'],{'sensor_days':1});db.add(SensorSeen(vehicle_id=ids['va'],key='sensor:gps:eye.temperature.1',label='Test',unit='°C',first_seen=now()-timedelta(days=2),last_seen=now()-timedelta(days=2)));db.commit()
    housekeeping(app.state.DB)
    with app.state.DB() as db:assert not db.scalar(select(SensorSeen))

def test_existing_history_seeds_sensor_catalog_idempotently(setup):
    from backend.goldi.dashboard import seed_catalog,configuration
    app,c,secret,ids=setup
    with app.state.DB() as db:
        db.add(ProviderSensor(vehicle_id=ids['va'],fingerprint='seed-zero',at=now()-timedelta(hours=1),metrics={'eye.temperature.1':{'value':0,'unit':'°C','quality':'valid'},'eye.temperature.2':{'value':None,'quality':'unavailable'}}));db.commit()
    seed_catalog(app.state.DB);seed_catalog(app.state.DB)
    with app.state.DB() as db:
        assert len(list(db.scalars(select(SensorSeen))))==1
        v=db.get(Vehicle,ids['va']);user=db.scalar(select(User).where(User.email=='a@test.local'));result=configuration(db,v,user)
        assert 'sensor:gps:eye.temperature.1' in result['widgets'] and 'sensor:gps:eye.temperature.2' not in result['widgets']

def test_password_change_requires_password_and_unused_2fa_and_revokes_sessions(setup):
    app,c,secret,ids=setup;login(c,secret)
    with app.state.DB() as db:
        user=db.scalar(select(User).where(User.email=='a@test.local'));user_id=user.id;original_totp=user.totp
        db.add(Session(id=digest('other-session'),user_id=user.id,csrf='other',expires=now()+timedelta(hours=1)));db.commit()
    code=pyotp.TOTP(secret).generate_otp(int(time.time())//30+1)
    body={'current_password':'A sufficiently long password','new_password':'A different sufficiently long password','code':code}
    assert c.post('/api/me/password',json={**body,'current_password':'wrong'}).status_code==401
    assert c.post('/api/me/password',json={**body,'new_password':'short'}).status_code==422
    assert c.post('/api/me/password',json={**body,'code':'000000'}).status_code==401
    result=c.post('/api/me/password',json=body);assert result.status_code==200,result.text
    assert c.get('/api/me').status_code==401
    with app.state.DB() as db:
        user=db.get(User,user_id);assert password_ok(user.password,body['new_password']) and user.totp==original_totp
        assert not db.scalar(select(Session).where(Session.user_id==user_id));assert not db.scalar(select(Challenge).where(Challenge.user_id==user_id))
    assert c.post('/api/auth/start',json={'email':'a@test.local','password':body['current_password']}).status_code==401
    result=c.post('/api/auth/start',json={'email':' A@TEST.LOCAL ','password':body['new_password']});assert result.status_code==200 and result.json()['stage']=='verify'
    assert c.get('/api/me').status_code==401

def test_multiple_accounts_unique_across_customers_case_insensitive(setup):
    app,c,secret,ids=setup;login(c,secret,'admin@test.local')
    for email in ('one@example.test','two@example.test'):
        r=c.post('/api/admin/users',json={'tenant_id':ids['a'],'email':email});assert r.status_code==200,r.text
    assert c.post('/api/admin/users',json={'tenant_id':ids['b'],'email':' ONE@EXAMPLE.TEST '}).status_code==409
    assert c.post('/api/admin/users',json={'tenant_id':ids['b'],'email':'no-address'}).status_code==422
    rows=c.get('/api/admin/users',params={'tenant_id':ids['a']}).json();assert len(rows)==3
    assert all(set(row)=={'id','email','active','mfa'} for row in rows)
    with app.state.DB() as db:
        db.add(User(email='ONE@EXAMPLE.TEST',password=passwords.hash('irrelevant'),role='customer',tenant_id=ids['b']))
        with pytest.raises(IntegrityError):db.commit()

def test_account_and_password_routes_csrf_and_roles(setup):
    app,c,secret,ids=setup;login(c,secret)
    assert c.get('/api/admin/users',params={'tenant_id':ids['a']}).status_code==403
    c.headers.pop('X-CSRF-Token')
    assert c.post('/api/me/password',json={'current_password':'irrelevant','new_password':'A different long password','code':'123456'}).status_code==403

@pytest.mark.parametrize('collision',[False,True])
def test_legacy_email_migration_never_merges_accounts(tmp_path,collision):
    from sqlalchemy import create_engine,text
    from sqlalchemy.orm import Session as DBSession
    url='sqlite:///'+str(tmp_path/'legacy.sqlite');engine=create_engine(url);Base.metadata.create_all(engine)
    with engine.begin() as conn:conn.execute(text('DROP INDEX uq_users_email_canonical'))
    with DBSession(engine) as db:
        db.add(User(email=' Legacy@Example.Test ',password='unchanged',role='admin'))
        if collision:db.add(User(email='legacy@example.test',password='other-unchanged',role='admin'))
        db.commit()
    engine.dispose()
    if collision:
        with pytest.raises(RuntimeError,match='Doppelte E-Mail'):database(url)
    else:
        engine,DB=database(url)
        with DB() as db:
            user=db.scalar(select(User));assert user.email=='legacy@example.test' and user.password=='unchanged'
            assert db.get(SchemaRevision,'account-email-v1')
        engine.dispose()
