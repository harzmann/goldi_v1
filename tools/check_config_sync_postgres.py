"""Exercise simultaneous portal/device changes in a disposable local PostgreSQL."""
import os,secrets,subprocess,sys,tempfile,time,uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psycopg,pyotp
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from backend.goldi.app import Settings,create_app
from backend.goldi.models import Tenant,Vehicle,Device,User
from backend.goldi.security import digest,passwords

def main():
    container='goldi-config-check-'+uuid.uuid4().hex[:10];password=secrets.token_urlsafe(24);env={**os.environ,'POSTGRES_PASSWORD':password}
    subprocess.run(['docker','run','--rm','--detach','--name',container,'--memory=256m','--cpus=1','--tmpfs','/var/lib/postgresql/data:rw,size=192m','--publish','127.0.0.1::5432','-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=goldi_config','postgres:17.12-bookworm'],env=env,check=True,stdout=subprocess.DEVNULL)
    app=None
    try:
        port=subprocess.check_output(['docker','inspect','--format','{{(index (index .NetworkSettings.Ports "5432/tcp") 0).HostPort}}',container],text=True).strip()
        for _ in range(60):
            try:
                with psycopg.connect(host='127.0.0.1',port=port,user='postgres',password=password,dbname='goldi_config',connect_timeout=1):pass
                break
            except psycopg.OperationalError:time.sleep(.25)
        else:raise RuntimeError('Test database did not start')
        with tempfile.TemporaryDirectory(prefix='goldi-config-pg-') as directory:
            key=Fernet.generate_key();secret=pyotp.random_base32();box=Fernet(key)
            app=create_app(Settings(f'postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/goldi_config',key.decode(),data_dir=directory,frontend='nonexistent'))
            with app.state.DB() as db:
                tenant=Tenant(name='Test');db.add(tenant);db.flush();vehicle=Vehicle(tenant_id=tenant.id,name='Testcamper',imei='900000000000092',source='direct');db.add(vehicle);db.flush()
                db.add(User(email='config@example.test',password=passwords.hash(password),role='customer',tenant_id=tenant.id,totp=box.encrypt(secret.encode()).decode(),change_password=False));device=Device(vehicle_id=vehicle.id,name='Test-Zentrale',token_hash=digest('synthetic-device-token'));db.add(device);db.flush();identifier=device.id;db.commit()
            portal=TestClient(app);start=portal.post('/api/auth/start',json={'email':'config@example.test','password':password}).json();finish=portal.post('/api/auth/finish',json={'challenge':start['challenge'],'code':pyotp.TOTP(secret).now()});assert finish.status_code==200
            portal.headers['X-CSRF-Token']=finish.json()['csrf'];portal.get('/api/centrals');path='/api/centrals/'+identifier+'/configuration'
            auth={'X-Goldi-Device-Id':identifier,'Authorization':'Bearer synthetic-device-token'}
            def device_request(body):
                with TestClient(app) as c:return c.post('/api/device/config-sync',json=body,headers=auth)
            def portal_request(body):
                with TestClient(app) as c:
                    c.cookies.update(portal.cookies);return c.put(path,json=body,headers={'X-CSRF-Token':portal.headers['X-CSRF-Token']})
            def config(interval):return {'version':2,'devices':[],'sample_interval_s':interval}
            with app.state.DB.kw['bind'].begin() as conn:
                conn.exec_driver_sql('CREATE FUNCTION config_check_delay() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN PERFORM pg_sleep(0.15); RETURN NEW; END $$')
                conn.exec_driver_sql('CREATE TRIGGER config_race_delay BEFORE UPDATE ON central_states FOR EACH ROW EXECUTE FUNCTION config_check_delay()')
            with TestClient(app) as c:base=c.get('/api/device/config',headers=auth).json()['revision']
            with ThreadPoolExecutor(2) as pool:results=list(pool.map(portal_request,[{**config(30),'expected_revision':base},{**config(90),'expected_revision':base}]))
            assert sorted(r.status_code for r in results)==[200,409]
            revision=portal.get(path).json()['revision'];body={'change_id':'same-change','base_revision':revision,'config':config(120)}
            with ThreadPoolExecutor(2) as pool:results=list(pool.map(device_request,[body,body]))
            assert all(r.status_code==200 for r in results) and results[0].json()==results[1].json()
            revision=results[0].json()['revision'];assert revision==base+2
            with ThreadPoolExecutor(2) as pool:
                a=pool.submit(portal_request,{**config(60),'expected_revision':revision});b=pool.submit(device_request,{'change_id':'parallel-local','base_revision':revision,'config':config(300)});remote,local=a.result(),b.result()
            assert local.status_code==200
            assert (remote.status_code==200 and local.json()['state']=='conflict') or (remote.status_code==409 and local.json()['state']=='applied')
            portal.close();app.state.DB.kw['bind'].dispose();app=None
        print('PostgreSQL: simultaneous portal revisions, duplicate local requests and portal/device conflict passed.')
    finally:
        if app:app.state.DB.kw['bind'].dispose()
        subprocess.run(['docker','rm','-f',container],check=True,stdout=subprocess.DEVNULL)

if __name__=='__main__':main()
