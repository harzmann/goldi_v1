"""Read-only central deployment checks; never prints configuration or credentials."""
import hashlib,json
from pathlib import Path
from sqlalchemy import select,func
from goldi.app import create_app
from goldi.models import *
from goldi.central_config import public,load
app=create_app();files=['app.py','models.py','centrals.py','central_api.py','central_config.py','central_backups.py','dashboard.py','retention.py']
with app.state.DB() as db:
    v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert v and v.name=='SIG JE 405'
    units=list(db.scalars(select(CentralState).where(CentralState.vehicle_id==v.id)));assert sum(u.state=='active' for u in units)<=1
    from cryptography.fernet import Fernet
    box=Fernet(app.state.settings.secret.encode())
    for unit in units:
        device=db.get(Device,unit.device_id);assert device.name!='Teltonika direct'
        cfg=public(load(device,box));assert all('key' not in row for row in cfg['devices'])
    assert db.scalar(select(func.count()).select_from(User))>0
print(json.dumps({'pilot':'SIG JE 405','central_count':len(units),'active_central_count':sum(u.state=='active' for u in units),'source_sha256':{f:hashlib.sha256((Path('/app/backend/goldi')/f).read_bytes()).hexdigest() for f in files}}))
