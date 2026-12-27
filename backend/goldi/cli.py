import argparse, json, secrets
from pathlib import Path
from sqlalchemy import select
from .app import Settings, create_app
from .models import User,Tenant,Vehicle,Device
from .provider import DEFAULT_MAPPING
from .security import passwords,digest

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('action',choices=['bootstrap','serve','provision-pilot','housekeeping','sync-cache']);parser.add_argument('--max-days',type=int,default=12); args=parser.parse_args()
    if args.action=='serve':
        import uvicorn
        uvicorn.run('goldi.app:create_app',factory=True,host='0.0.0.0',port=8097,access_log=False,workers=1)
        return
    app=create_app(); cfg=app.state.settings
    if args.action in ('housekeeping','sync-cache'):
        from .dashboard import seed_catalog
        seed_catalog(app.state.DB)
        from .retention import housekeeping,index_legacy
        from .models import SchemaRevision
        while True:
            with app.state.DB() as db:
                count=index_legacy(db);db.commit()
            if count<500:break
        with app.state.DB() as db:
            if not db.get(SchemaRevision,'tracking-retention-v1'):db.add(SchemaRevision(version='tracking-retention-v1'));db.commit()
        if args.action=='housekeeping':print(json.dumps(housekeeping(app.state.DB)))
        else:
            import asyncio
            if not 1<=args.max_days<=10000:raise SystemExit('max-days must be 1..10000')
            result=asyncio.run(__import__('goldi.telemetry',fromlist=['sync_cache']).sync_cache(app.state.telemetry,args.max_days));print(json.dumps(result))
            if result['errors']:raise SystemExit(1)
        return
    if args.action=='provision-pilot':
        with app.state.DB() as db:
            vehicle=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'))
            if not vehicle: raise SystemExit('Bootstrap the pilot first')
            if db.scalar(select(Device).where(Device.vehicle_id==vehicle.id)): raise SystemExit('Pilot device already exists; token will not be replaced')
            token=secrets.token_urlsafe(40);device=Device(vehicle_id=vehicle.id,name='goldi SIG JE 405',token_hash=digest(token));db.add(device);db.commit()
            path=Path(cfg.data_dir)/'pilot-device.json';path.write_text(json.dumps({'server_url':cfg.public_url,'device_id':device.id,'device_token':token},indent=2));path.chmod(0o600)
            print('Private device access created:',path)
        return
    with app.state.DB() as db:
        if db.scalar(select(User).where(User.role=='admin')): raise SystemExit('Administrator exists; bootstrap will not replace credentials.')
        password=secrets.token_urlsafe(22)
        u=User(email='admin@goldi.local',password=passwords.hash(password),role='admin')
        t=Tenant(name='goldi Pilot',contact='Pilotfahrzeug',status='pilot'); db.add_all([u,t]); db.flush()
        v=Vehicle(tenant_id=t.id,name='SIG JE 405',imei='354017111433286',source='hybrid',provider_name='SIG JE 405',mapping=DEFAULT_MAPPING); db.add(v); db.commit()
        path=Path(cfg.data_dir)/'initial-access.json'
        path.write_text(json.dumps({'url':cfg.public_url,'email':u.email,'temporary_password':password,'vehicle_id':v.id,'tenant_id':t.id,'totp_enrollment_required':True},indent=2),encoding='utf-8'); path.chmod(0o600)
        print('Bootstrap completed. Private credentials:',path)
if __name__=='__main__': main()
