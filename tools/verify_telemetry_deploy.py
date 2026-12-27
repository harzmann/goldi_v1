"""Read-only aggregate verification after telemetry deployment."""
import json,hashlib,asyncio
from pathlib import Path
from sqlalchemy import select,func
from goldi.app import create_app
from goldi.models import *
from goldi import telemetry,telemetry_api,retention
app=create_app();service=app.state.telemetry
with app.state.DB() as db:
    v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert v and v.name=='SIG JE 405'
    connections=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id)));assert len(connections)>=1
    assert sum(c.tracking for c in connections)==1
    active=next(c for c in connections if c.tracking);public=telemetry.connection_view(active);assert 'secret' not in public and 'api_key' not in public
    for model,kind in [(TrackRecord,'track'),(ProviderSensor,'sensor')]:
        q=select(func.count()).select_from(model).outerjoin(TelemetryOrigin,(TelemetryOrigin.record_id==model.id)&(TelemetryOrigin.kind==kind)).where(model.vehicle_id==v.id,TelemetryOrigin.record_id==None)
        if kind=='track':q=q.where(model.source=='gps')
        assert db.scalar(q)==0,'Missing cache origin'
    channels=telemetry_api.definitions(service,db,v);assert channels
    data=asyncio.run(service.client(active).latest(active.imei,active.mapping));assert data['metrics']
    policy=retention.rules(db,v)['effective'];assert max(policy.values())<=365
    files=['app.py','models.py','telemetry.py','telemetry_api.py','provider.py','tracking.py','dashboard.py','retention.py','cli.py']
    print(json.dumps({'pilot':'SIG JE 405','tracking_sources':sum(c.tracking for c in connections),'connections':len(connections),'configured_channels':len(channels),'provider_read_verified':True,'cache_origins_complete':True,'source_sha256':{f:hashlib.sha256((Path('/app/backend/goldi')/f).read_bytes()).hexdigest() for f in files}}))
