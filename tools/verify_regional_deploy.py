"""Read-only deployment check, without user sessions or credential output."""
import hashlib,json
from datetime import datetime
from pathlib import Path
from sqlalchemy import select
from goldi.app import create_app
from goldi.models import Vehicle,TenantRegional
from goldi.regional import DEFAULT,settings,local_to_utc

app=create_app()
with app.state.DB() as db:
    vehicle=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert vehicle
    regional=settings(db,vehicle.tenant_id)
    assert regional==DEFAULT
    assert db.scalar(select(TenantRegional).where(TenantRegional.tenant_id==vehicle.tenant_id)) is None
assert local_to_utc('2026-01-15T13:00','Europe/Berlin')==datetime(2026,1,15,12)
assert local_to_utc('2026-07-15T14:00','Europe/Berlin')==datetime(2026,7,15,12)
assert local_to_utc('2026-10-25T02:30','Europe/Berlin',1)==datetime(2026,10,25,1,30)
files=['backend/goldi/app.py','backend/goldi/models.py','backend/goldi/regional.py','backend/goldi/provider.py','backend/goldi/companion.py']
print(json.dumps({'customer_default':regional,'winter_summer_offsets_verified':True,'autumn_repeated_hour_verified':True,'source_sha256':{f:hashlib.sha256((Path('/app')/f).read_bytes()).hexdigest() for f in files}}))
