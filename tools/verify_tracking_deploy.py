"""Read-only deployment check, executed inside goldi-api; prints aggregate data only."""
import json
from datetime import timedelta
from sqlalchemy import select,func
from goldi.app import create_app
from goldi.models import *
from goldi.retention import rules,cutoff
from goldi.tracking import route
app=create_app()
with app.state.DB() as db:
    v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'))
    assert v and db.get(SchemaRevision,'tracking-retention-v1')
    policy=rules(db,v)['effective'];assert policy=={'gps_cache_days':90,'teltonika_raw_days':365,'sensor_days':365}
    days=list(db.scalars(select(CacheDay).where(CacheDay.vehicle_id==v.id,CacheDay.day>=cutoff(90))))
    points=db.scalar(select(func.count()).select_from(TrackRecord).where(TrackRecord.vehicle_id==v.id,TrackRecord.source=='gps'))
    sensors=db.scalar(select(func.count()).select_from(ProviderSensor).where(ProviderSensor.vehicle_id==v.id))
    data=route(db,v,cutoff(90),now());last=db.scalar(select(MaintenanceRun).where(MaintenanceRun.kind=='housekeeping').order_by(MaintenanceRun.started_at.desc()))
    assert last and last.ok and len(days)==90
    print(json.dumps({'cache_days':len(days),'empty_days':sum(d.row_count==0 for d in days),'provider_records':points,'sensor_samples':sensors,'route_points':data['points'],'route_segments':len(data['segments']),'approximate_km':data['distance_km'],'housekeeping_ok':last.ok,'housekeeping_at':last.finished_at.isoformat()+'Z','policy':policy}))
