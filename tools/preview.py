"""Loopback-only UI verification with a separate test database and real read-only provider."""
import json,secrets
from pathlib import Path
from cryptography.fernet import Fernet
import pyotp
from fastapi import FastAPI
from sqlalchemy import select
from backend.goldi.app import Settings,create_app
from backend.goldi.models import User,Tenant,Vehicle
from backend.goldi.security import passwords
from backend.goldi.provider import DEFAULT_MAPPING
from private_paths import PRIVATE
root=PRIVATE/'ui-preview';root.mkdir(parents=True,exist_ok=True)
access=root/'access.json'
if not access.exists():access.write_text(json.dumps({'master':Fernet.generate_key().decode(),'password':secrets.token_urlsafe(24),'totp':pyotp.random_base32(),'email':'preview@goldi.local'}))
d=json.loads(access.read_text());box=Fernet(d['master'].encode())
child=create_app(Settings('sqlite:///'+str(root/'db.sqlite'),d['master'],public_url='http://127.0.0.1:8098/goldi',gps_key=(PRIVATE/'gpsserver.key').read_text().strip(),data_dir=str(root),frontend='frontend/dist'))
with child.state.DB() as db:
    if not db.scalar(select(User)):
        tenant=Tenant(name='UI Prüfung');db.add(tenant);db.flush()
        db.add(User(email=d['email'],password=passwords.hash(d['password']),totp=box.encrypt(d['totp'].encode()).decode(),change_password=False,role='admin'))
        db.add(Vehicle(name='SIG JE 405',imei='354017111433286',source='hybrid',provider_name='SIG JE 405',tenant_id=tenant.id,mapping=DEFAULT_MAPPING));db.commit()
app=FastAPI();app.mount('/goldi',child)
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8098,access_log=False)
