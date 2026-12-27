"""Prepare/restore the existing private preview vehicle for customer feature tests."""
import sys,json,base64,asyncio
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from preview import child,root
from backend.goldi.models import *
from backend.goldi.security import passwords
from cryptography.fernet import Fernet
from sqlalchemy import select,delete
from PIL import Image,ImageDraw
from provision_pilot_context import make_scope
assert child.state.settings.public_url=='http://127.0.0.1:8098/goldi' and child.state.settings.database_url.startswith('sqlite:')
mode=sys.argv[1];snapshot=root/'vehicle-feature-snapshot.json'
with child.state.DB() as db:
    vehicle=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert vehicle
    if mode=='setup':
        assert not snapshot.exists(),'Restore the previous fixture first'
        row=db.get(VehiclePresentation,vehicle.id)
        saved={'mapping':vehicle.mapping,'presentation':None if not row else {'photo':base64.b64encode(row.photo).decode() if row.photo else None,'photo_version':row.photo_version,'settings':row.settings}}
        region=db.get(TenantRegional,vehicle.tenant_id);saved['regional']={k:getattr(region,k) for k in ('country','locale','timezone')} if region else None
        snapshot.write_text(json.dumps(saved),encoding='utf-8')
        access=json.loads((root/'access.json').read_text(encoding='utf-8'))
        db.add(User(email='vehicle-features@goldi.local',password=passwords.hash(access['password']),role='customer',tenant_id=vehicle.tenant_id,totp=Fernet(access['master'].encode()).encrypt(access['totp'].encode()).decode(),change_password=False))
        scope=asyncio.run(make_scope(child.state.provider))
        if not row:row=VehiclePresentation(vehicle_id=vehicle.id);db.add(row)
        row.settings={**(row.settings or {}),**scope}
        image=Image.new('RGB',(640,300),'#e9dcba');draw=ImageDraw.Draw(image);draw.rounded_rectangle((70,60,570,230),20,fill='#30485b');draw.rectangle((110,90,280,160),fill='#b2cad5');draw.ellipse((140,200,210,270),fill='#272727');draw.ellipse((430,200,500,270),fill='#272727');image.save(root/'vehicle-upload-fixture.png')
    elif mode=='cleanup':
        saved=json.loads(snapshot.read_text(encoding='utf-8'));vehicle.mapping=saved['mapping']
        region=db.get(TenantRegional,vehicle.tenant_id)
        if saved.get('regional'):
            if not region:region=TenantRegional(tenant_id=vehicle.tenant_id);db.add(region)
            for k,value in saved['regional'].items():setattr(region,k,value)
        elif region:db.delete(region)
        user=db.scalar(select(User).where(User.email=='vehicle-features@goldi.local'))
        if user:
            for model in (Session,Challenge,DashboardPreference):db.execute(delete(model).where(model.user_id==user.id))
            db.delete(user)
        db.execute(delete(SensorSeen).where(SensorSeen.vehicle_id==vehicle.id,SensorSeen.key.like('sensor:gps:custom.%')))
        row=db.get(VehiclePresentation,vehicle.id)
        if saved['presentation']:
            original=saved['presentation'];row.photo=base64.b64decode(original['photo']) if original['photo'] else None;row.photo_version=original['photo_version'];row.settings=original['settings']
        elif row:db.delete(row)
    else:raise SystemExit('Expected setup or cleanup')
    db.commit()
if mode=='cleanup':snapshot.unlink()
print('Local vehicle feature fixture:',mode)
