"""Isolated loopback fixture for central maintenance browser verification."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.private_paths import PRIVATE
from backend.goldi.app import Settings,create_app
from backend.goldi.models import *
from backend.goldi.security import passwords
from cryptography.fernet import Fernet
from sqlalchemy import select
from fastapi import FastAPI
root=PRIVATE/'central-preview';root.mkdir(parents=True,exist_ok=True)
a=json.loads((PRIVATE/'ui-preview/access.json').read_text());box=Fernet(a['master'].encode())
child=create_app(Settings('sqlite:///'+str(root/'db.sqlite'),a['master'],public_url='http://127.0.0.1:8098/goldi',data_dir=str(root),frontend='frontend/dist'))
with child.state.DB() as db:
    if not db.scalar(select(User)):
        t=Tenant(name='Wartungsprüfung');db.add(t);db.flush()
        db.add(User(email='central-preview@goldi.local',password=passwords.hash(a['password']),totp=box.encrypt(a['totp'].encode()).decode(),change_password=False,role='customer',tenant_id=t.id))
        db.add(Vehicle(name='Testcamper',imei='900000000000095',source='direct',tenant_id=t.id));db.commit()
app=FastAPI();app.mount('/goldi',child)
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8098,access_log=False)
