"""Remove only the quota browser test fixture from the private loopback preview."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preview import child
from backend.goldi.models import *
from sqlalchemy import select,delete
assert child.state.settings.public_url=='http://127.0.0.1:8098/goldi' and child.state.settings.database_url.startswith('sqlite:')
with child.state.DB() as db:
    tenants=list(db.scalars(select(Tenant).where(Tenant.name=='Kontingentprüfung UI')))
    for tenant in tenants:
        # This fixture creates no devices or uploaded data; foreign keys protect against unexpected data.
        vehicles=list(db.scalars(select(Vehicle).where(Vehicle.tenant_id==tenant.id)))
        assert all(v.name=='Testfahrzeug Kontingent' and v.imei=='900000000000091' for v in vehicles)
        assert not db.scalar(select(Device).join(Vehicle).where(Vehicle.tenant_id==tenant.id))
        db.execute(delete(TenantRegional).where(TenantRegional.tenant_id==tenant.id))
        db.execute(delete(VehicleQuota).where(VehicleQuota.tenant_id==tenant.id));db.execute(delete(RetentionPolicy).where(RetentionPolicy.tenant_id==tenant.id))
        for vehicle in vehicles:db.delete(vehicle)
        db.flush();db.delete(tenant)
    db.commit()
print('Local quota UI fixture removed:',len(tenants),'test customers')
