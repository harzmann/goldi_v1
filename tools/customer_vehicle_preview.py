"""Prepare/remove only the local customer self-service browser fixture."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preview import child,root
from backend.goldi.models import *
from backend.goldi.security import passwords
from cryptography.fernet import Fernet
from sqlalchemy import select,delete,or_
assert child.state.settings.public_url=='http://127.0.0.1:8098/goldi' and child.state.settings.database_url.startswith('sqlite:')
mode=sys.argv[1];assert mode in ('setup','cleanup')
with child.state.DB() as db:
    tenant=db.scalar(select(Tenant).where(Tenant.name=='Kundenanlage UI'))
    if mode=='setup':
        assert not tenant,'Remove old fixture first'
        access=json.loads((root/'access.json').read_text(encoding='utf-8'));tenant=Tenant(name='Kundenanlage UI');db.add(tenant);db.flush()
        db.add(VehicleQuota(tenant_id=tenant.id,vehicle_limit=1))
        db.add(User(email='customer-preview@goldi.local',password=passwords.hash(access['password']),role='customer',tenant_id=tenant.id,totp=Fernet(access['master'].encode()).encrypt(access['totp'].encode()).decode(),change_password=False))
    elif tenant:
        users=list(db.scalars(select(User).where(User.tenant_id==tenant.id)));vehicles=list(db.scalars(select(Vehicle).where(Vehicle.tenant_id==tenant.id)))
        assert all(u.email=='customer-preview@goldi.local' for u in users)
        assert all(v.imei=='900000000000092' for v in vehicles)
        assert not db.scalar(select(Device).join(Vehicle).where(Vehicle.tenant_id==tenant.id))
        for user in users:
            db.execute(delete(Session).where(Session.user_id==user.id));db.execute(delete(Challenge).where(Challenge.user_id==user.id));db.delete(user)
        db.execute(delete(RetentionPolicy).where(or_(RetentionPolicy.tenant_id==tenant.id,RetentionPolicy.vehicle_id.in_([v.id for v in vehicles]))))
        db.execute(delete(VehicleQuota).where(VehicleQuota.tenant_id==tenant.id))
        for vehicle in vehicles:db.delete(vehicle)
        db.flush();db.delete(tenant)
    db.commit()
print('Local customer vehicle fixture:',mode)
