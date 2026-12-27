"""Run the pilot portal browser check against a disposable loopback database."""
import os,secrets,socket,subprocess,sys,tempfile,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pyotp,uvicorn
from cryptography.fernet import Fernet
from backend.goldi.app import Settings,create_app
from backend.goldi.models import Tenant,Vehicle,User,Release
from backend.goldi.security import passwords

def main():
    with tempfile.TemporaryDirectory(prefix='goldi-pilot-ui-') as directory:
        secret=pyotp.random_base32();password=secrets.token_urlsafe(24);key=Fernet.generate_key();box=Fernet(key)
        listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(128);port=listener.getsockname()[1]
        app=create_app(Settings('sqlite:///'+str(Path(directory)/'db.sqlite'),key.decode(),public_url=f'http://127.0.0.1:{port}',data_dir=directory,frontend='frontend/dist'))
        with app.state.DB() as db:
            tenant=Tenant(name='Synthetischer Pilot');db.add(tenant);db.flush()
            db.add(User(email='pilot-ui@example.test',password=passwords.hash(password),totp=box.encrypt(secret.encode()).decode(),change_password=False,role='customer',tenant_id=tenant.id))
            db.add(Vehicle(name='Pilot Testcamper',imei='900000000000091',source='direct',tenant_id=tenant.id))
            for label,target in [('central','esp32s3-central'),('mini','esp32s3-mini')]:
                db.add(Release(id='ui-'+label,version='ui-'+label+'-version',target=target,sha256='0'*64,path=str(Path(directory)/'not-an-image'),size=1024,signature='fixture-only',approved=True))
            db.commit()
        server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=0,access_log=False,log_level='error'))
        thread=threading.Thread(target=lambda:server.run(sockets=[listener]),daemon=True);thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.1)
            if not server.started:raise RuntimeError('Fixture did not start')
            port=server.servers[0].sockets[0].getsockname()[1]
            env={**os.environ,'GOLDI_PILOT_PORT':str(port),'GOLDI_PILOT_PASSWORD':password,'GOLDI_PILOT_CODE':pyotp.TOTP(secret).now()}
            subprocess.run(['node','tools/check_pilot_portal.cjs'],env=env,check=True)
        finally:
            server.should_exit=True;thread.join(10);listener.close();app.state.DB.kw['bind'].dispose()

if __name__=='__main__':main()
