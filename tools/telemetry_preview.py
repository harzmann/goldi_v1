"""Local synthetic fixture for telemetry, sensor destinations and tracking UI."""
import json,sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.private_paths import PRIVATE
from backend.goldi.app import Settings,create_app
from backend.goldi.models import *
from backend.goldi.security import passwords
from cryptography.fernet import Fernet
from sqlalchemy import select
from fastapi import FastAPI
from datetime import timedelta
class Provider:
    async def latest(self,imei,mapping):
        from backend.goldi.provider import metrics
        p={'io66':12560,'io67':3900,'io10800':1843,'io10804':57}
        return {'at':now().isoformat()+'Z','received_at':now().isoformat()+'Z','provider_name':'Testcamper','location':{'lat':48.1,'lng':9.2,'available':True,'valid':True,'at':now().isoformat()+'Z'},'metrics':metrics(p,mapping),'parameters':p,'details':{'plate_number':'TEST 001','odometer':12345},'speed':0}
    async def locations(self,imeis):return {i:{'lat':48.1,'lng':9.2,'available':True,'valid':True,'at':now().isoformat()+'Z'} for i in imeis}
    async def history(self,imei,mapping,hours):return [{'at':(now()-timedelta(minutes=i)).isoformat()+'Z','metrics':(await self.latest(imei,mapping))['metrics']} for i in reversed(range(5))]
root=PRIVATE/os.environ.get('GOLDI_TELEMETRY_FIXTURE','telemetry-preview');root.mkdir(parents=True,exist_ok=True);a=json.loads((PRIVATE/'ui-preview/access.json').read_text());box=Fernet(a['master'].encode())
child=create_app(Settings('sqlite:///'+str(root/'db.sqlite'),a['master'],public_url='http://127.0.0.1:8098/goldi',data_dir=str(root),frontend='frontend/dist'),Provider());child.state.telemetry.provider_factory=lambda base,key:Provider()
with child.state.DB() as db:
    if not db.scalar(select(User)):
        t=Tenant(name='Telematikprüfung');db.add(t);db.flush();db.add(User(email='telemetry-preview@goldi.local',password=passwords.hash(a['password']),totp=box.encrypt(a['totp'].encode()).decode(),change_password=False,role='customer',tenant_id=t.id))
        db.add(Vehicle(name='Testcamper',imei='900000000000096',source='gps_reference',tenant_id=t.id));db.add(Vehicle(name='Camper ohne Tracking',imei='900000000000097',source='direct',tenant_id=t.id));db.commit()
app=FastAPI();app.mount('/goldi',child)
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8098,access_log=False)
