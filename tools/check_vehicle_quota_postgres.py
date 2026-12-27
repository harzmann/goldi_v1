"""Concurrent HTTP quota check in a disposable local PostgreSQL database only."""
import os,secrets,subprocess,json,time,threading
from concurrent.futures import ThreadPoolExecutor
import psycopg,pyotp
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from backend.goldi.app import Settings,create_app
from backend.goldi.models import User
from backend.goldi.security import passwords

def main():
    name='goldi-quota-test';password=secrets.token_urlsafe(24)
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
            conn.exec_driver_sql('CREATE TRIGGER quota_race_delay BEFORE INSERT ON vehicles FOR EACH ROW EXECUTE FUNCTION quota_test_delay()')
        with TestClient(app) as client:
            start=client.post('/api/auth/start',json={'email':'quota-test@example.test','password':password});assert start.status_code==200
            finish=client.post('/api/auth/finish',json={'challenge':start.json()['challenge'],'code':pyotp.TOTP(secret).now()});assert finish.status_code==200
            client.headers['X-CSRF-Token']=finish.json()['csrf']
            for attempt in range(3):
                tenant=client.post('/api/admin/customers',json={'name':f'Concurrent test {attempt}','vehicle_limit':1}).json()['id'];barrier=threading.Barrier(2)
                with app.state.DB() as db:
                    db.add(User(email=f'customer-{attempt}@example.test',password=passwords.hash(password),role='customer',tenant_id=tenant,totp=Fernet(key.encode()).encrypt(secret.encode()).decode(),change_password=False));db.commit()
                own=TestClient(app)
                start=own.post('/api/auth/start',json={'email':f'customer-{attempt}@example.test','password':password})
                finish_own=own.post('/api/auth/finish',json={'challenge':start.json()['challenge'],'code':pyotp.TOTP(secret).now()});assert finish_own.status_code==200
                own.headers['X-CSRF-Token']=finish_own.json()['csrf']
                def create(index):
                    with TestClient(app) as parallel:
                        administrator=attempt==0 or attempt==2 and index==2
                        identity=client if administrator else own
                        parallel.cookies.update(identity.cookies);parallel.headers['X-CSRF-Token']=identity.headers['X-CSRF-Token'];barrier.wait()
                        payload={'name':'Concurrent test','imei':str(900000000000000+attempt*10+index)}
                        if administrator:payload.update(tenant_id=tenant,source='direct')
                        return parallel.post('/api/admin/vehicles' if administrator else '/api/vehicles',json=payload).status_code
                with ThreadPoolExecutor(max_workers=2) as pool:codes=sorted(pool.map(create,[1,2]))
                assert codes==[200,409],codes
                row=next(c for c in client.get('/api/admin/customers').json() if c['id']==tenant);assert row['vehicle_count']==1
                assert own.get('/api/customer/vehicle-quota').json()['can_create'] is False;own.close()
        print('PostgreSQL quota race verified: admin/admin, customer/customer and mixed simultaneous request pairs; exactly one vehicle per customer.')
    finally:
        if app:app.state.DB.kw['bind'].dispose()
        subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,check=True)

if __name__=='__main__':main()
