"""Local-only isolated fixture for dashboard and password browser checks."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preview import child,root
from backend.goldi.models import *
from backend.goldi.security import passwords,digest
from cryptography.fernet import Fernet
from sqlalchemy import select,delete,or_
assert child.state.settings.public_url=='http://127.0.0.1:8098/goldi' and child.state.settings.database_url.startswith('sqlite:')
mode=sys.argv[1];assert mode in ('setup','cleanup')
with child.state.DB() as db:
    tenant=db.scalar(select(Tenant).where(Tenant.name=='Dashboard UI'))
    if mode=='setup':
        assert not tenant,'Remove old fixture first'
        access=json.loads((root/'access.json').read_text(encoding='utf-8'));tenant=Tenant(name='Dashboard UI');db.add(tenant);db.flush()
        db.add(User(email='dashboard-preview@goldi.local',password=passwords.hash(access['password']),role='customer',tenant_id=tenant.id,totp=Fernet(access['master'].encode()).encrypt(access['totp'].encode()).decode(),change_password=False))
        v=Vehicle(tenant_id=tenant.id,name='Dashboard Camper',imei='900000000000094',source='direct');db.add(v);db.flush()
        device=Device(vehicle_id=v.id,name='Dashboard Sensor',token_hash=digest('local-preview-only'),last_seen=now());db.add(device);db.flush()
        db.add(Batch(device_id=device.id,event_id='dashboard-preview',payload={'event_id':'dashboard-preview','measured_at':now().isoformat()+'Z','time_valid':True,'metrics':{'test-shunt':{'name':'Test-Shunt','voltage_v':12.5,'current_a':0,'soc_percent':67}}}))
    elif tenant:
        users=list(db.scalars(select(User).where(User.tenant_id==tenant.id)));vehicles=list(db.scalars(select(Vehicle).where(Vehicle.tenant_id==tenant.id)))
        assert all(u.email in ('dashboard-preview@goldi.local','dash-extra-1@example.test','dash-extra-2@example.test') for u in users)
        assert all(v.imei=='900000000000094' for v in vehicles)
        for user in users:
            for model,condition in [(Session,Session.user_id==user.id),(Challenge,Challenge.user_id==user.id),(DashboardPreference,DashboardPreference.user_id==user.id)]:db.execute(delete(model).where(condition))
            db.delete(user)
        for vehicle in vehicles:
            for device in db.scalars(select(Device).where(Device.vehicle_id==vehicle.id)):
                for batch in db.scalars(select(Batch).where(Batch.device_id==device.id)):
                    db.execute(delete(BatchClock).where(BatchClock.batch_id==batch.id));db.delete(batch)
                db.execute(delete(Receipt).where(Receipt.device_id==device.id));db.flush();db.delete(device)
            for model in (SensorSeen,DashboardPreference):db.execute(delete(model).where(model.vehicle_id==vehicle.id))
            db.execute(delete(RetentionPolicy).where(RetentionPolicy.vehicle_id==vehicle.id));db.flush();db.delete(vehicle)
        db.execute(delete(RetentionPolicy).where(RetentionPolicy.tenant_id==tenant.id));db.execute(delete(VehicleQuota).where(VehicleQuota.tenant_id==tenant.id));db.flush();db.delete(tenant)
    db.commit()
print('Local dashboard fixture:',mode)
