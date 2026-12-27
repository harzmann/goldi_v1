"""Concurrent central lifecycle check in a disposable local PostgreSQL database only."""
import os,secrets,subprocess,json,time,threading
from concurrent.futures import ThreadPoolExecutor
import psycopg,pyotp
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from backend.goldi.app import Settings,create_app
from backend.goldi.models import User
from backend.goldi.security import passwords

def main():
    name='goldi-central-test';password=secrets.token_urlsafe(24)
    env={**os.environ,'POSTGRES_PASSWORD':password}
    subprocess.run(['docker','run','--rm','--detach','--name',name,'--memory=192m','--cpus=1','--tmpfs','/var/lib/postgresql/data:rw,size=192m','--publish','127.0.0.1::5432','-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=goldi_quota','postgres:17.12-bookworm'],env=env,stdout=subprocess.DEVNULL,check=True)
    app=None
    try:
        state=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
        port=state['NetworkSettings']['Ports']['5432/tcp'][0]['HostPort']
        for _ in range(60):
            try:
                with psycopg.connect(host='127.0.0.1',port=port,user='postgres',password=password,dbname='goldi_quota',connect_timeout=1):pass
                break
            except psycopg.OperationalError:time.sleep(.4)
        else:raise RuntimeError('Test database did not start')
        key=Fernet.generate_key().decode();secret=pyotp.random_base32()
        app=create_app(Settings(f'postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/goldi_quota',key,frontend='nonexistent'))
        with app.state.DB() as db:
            db.add(User(email='quota-test@example.test',password=passwords.hash(password),role='admin',totp=Fernet(key.encode()).encrypt(secret.encode()).decode(),change_password=False));db.commit()
        with app.state.DB.kw['bind'].begin() as conn:
            conn.exec_driver_sql('CREATE FUNCTION quota_test_delay() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(0.25); RETURN NEW; END $$')
            conn.exec_driver_sql('CREATE TRIGGER quota_race_delay BEFORE INSERT ON central_states FOR EACH ROW EXECUTE FUNCTION quota_test_delay()')
        with TestClient(app) as client:
            start=client.post('/api/auth/start',json={'email':'quota-test@example.test','password':password});assert start.status_code==200
            finish=client.post('/api/auth/finish',json={'challenge':start.json()['challenge'],'code':pyotp.TOTP(secret).now()});assert finish.status_code==200
            client.headers['X-CSRF-Token']=finish.json()['csrf']
            from backend.goldi.models import CentralState,CentralInterval,Vehicle,Device
            from sqlalchemy import select
            tenant=client.post('/api/admin/customers',json={'name':'Central race','vehicle_limit':5}).json()['id']
            v=client.post('/api/admin/vehicles',json={'tenant_id':tenant,'name':'Race','imei':'900000000000097','source':'direct'}).json()['id']
            for round in range(3):
                barrier=threading.Barrier(2)
                def create(index):
                    with TestClient(app) as own:
                        own.cookies.update(client.cookies);own.headers['X-CSRF-Token']=client.headers['X-CSRF-Token'];barrier.wait()
                        return own.post('/api/centrals',json={'vehicle_id':v,'name':'Race '+str(index),'acknowledge_additional':True})
                with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(create,[1,2]))
                assert all(r.status_code==200 for r in rows),[r.status_code for r in rows]
                units=[r.json() for r in rows];barrier=threading.Barrier(2)
                def activate(unit):
                    with TestClient(app) as own:
                        own.cookies.update(client.cookies);own.headers['X-CSRF-Token']=client.headers['X-CSRF-Token'];barrier.wait()
                        return own.put('/api/centrals/'+unit['id']+'/state',json={'state':'active'}).status_code
                with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(activate,units))
                assert codes==[200,200],codes
                with app.state.DB() as db:
                    assert len(list(db.scalars(select(CentralState).where(CentralState.vehicle_id==v,CentralState.state=='active'))))==1
                    assert len(list(db.scalars(select(CentralInterval).join(Device).where(Device.vehicle_id==v,CentralInterval.end==None))))==1
        print('PostgreSQL central race verified: simultaneous registration and activation; one active central and one open interval.')
    finally:
        if app:app.state.DB.kw['bind'].dispose()
        subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,check=True)

if __name__=='__main__':main()
