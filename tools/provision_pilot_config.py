"""One-time baseline for the supplied vehicle; preserves any existing customer configuration."""
import json
from cryptography.fernet import Fernet
from sqlalchemy import select
from goldi.app import create_app
from goldi.models import Device,Vehicle
app=create_app()
with app.state.DB() as db:
    device=db.scalar(select(Device).join(Vehicle).where(Vehicle.imei=='354017111433286',Device.name=='goldi SIG JE 405'))
    if not device:raise SystemExit('Pilot device not found')
    if device.config:print('Existing sensor configuration preserved')
    else:
        value={'victron':[{'name':name,'mac':'','key':'','record_type':kind} for name,kind in [('SmartShunt',2),('SmartSolar',1),('Orion-Tr Smart',4),('BMV-712 Smart',2)]],
               'eye':[{'mac':'7C:D9:F4:11:C8:2C','name':'EYE 1'},{'mac':'7C:D9:F4:11:00:A3','name':'EYE 2'}],'beacons':[],'modules':[]}
        device.config=Fernet(app.state.settings.secret.encode()).encrypt(json.dumps(value).encode()).decode();db.commit();print('Pilot EYE baseline configured; four Victron devices await credentials')
