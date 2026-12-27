"""UTC-calendar retention, customer defaults and per-field vehicle overrides."""
import copy,hashlib,json
from datetime import datetime,timedelta,timezone
from sqlalchemy import select,delete,func
from .models import *
DEFAULTS={'gps_cache_days':90,'teltonika_raw_days':365,'sensor_days':365}
MAX_DAYS=365

def cutoff(days,at=None):
    value=at or now()
    return value.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=max(1,min(365,int(days)))-1)

def utc(value):
    if not isinstance(value,str):return None
    try:
        value=datetime.fromisoformat(value.replace('Z','+00:00'))
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
    except (ValueError,OverflowError):return None

def rules(db,vehicle):
    customer=db.get(RetentionPolicy,'tenant:'+vehicle.tenant_id)
    override=db.get(RetentionPolicy,'vehicle:'+vehicle.id)
    inherited={k:max(1,min(365,getattr(customer,k,None) or default)) for k,default in DEFAULTS.items()}
    explicit={k:getattr(override,k,None) for k in DEFAULTS}
    effective={k:max(1,min(365,explicit[k] if explicit[k] is not None else inherited[k])) for k in DEFAULTS}
    return {'customer':inherited,'override':explicit,'effective':effective,'maximum_days':365,'housekeeping_utc':'00:00'}

def customer_rules(db,tenant_id):
    row=db.get(RetentionPolicy,'tenant:'+tenant_id)
    return {k:max(1,min(365,getattr(row,k,None) or default)) for k,default in DEFAULTS.items()}

def save_rules(db,scope,identifier,values):
    key=scope+':'+identifier;row=db.get(RetentionPolicy,key)
    if not row:
        row=RetentionPolicy(id=key,**{scope+'_id':identifier});db.add(row)
    for k in DEFAULTS:
        if k not in values:continue
        v=values[k]
        if v is not None and (type(v) is not int or not 1<=v<=365):raise ValueError('Retention must be 1..365 days')
        setattr(row,k,v)

def fingerprint(payload):return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()).hexdigest()

def batch_at(payload,received):
    measured=utc(payload.get('measured_at')) if payload.get('time_valid') else None
    return measured if measured and measured<=received+timedelta(minutes=5) else received

def filtered_payload(payload,at,policy,kind,clock=None):
    sensor=at>=cutoff(policy['sensor_days'],clock)
    raw=kind=='teltonika' and at>=cutoff(policy['teltonika_raw_days'],clock)
    if not sensor and not raw:return None
    value=copy.deepcopy(payload)
    if not sensor:
        value['metrics']={};value['status']={'source':'teltonika-direct'}
    if sensor:
        bound=cutoff(policy['sensor_days'],clock)
        value['metrics']={key:metric for key,metric in value.get('metrics',{}).items() if not isinstance(metric,dict) or 'received_at' not in metric or (utc(metric['received_at']) or datetime.min)>=bound}
    if kind=='teltonika' and not raw:value['events']=[]
    return value

def store_batch(db,device,payload,kind='sensor',clock=None):
    clock=clock or now();hashvalue=fingerprint(payload)
    receipt=db.scalar(select(Receipt).where(Receipt.device_id==device.id,Receipt.event_id==payload['event_id']))
    old=db.scalar(select(Batch).where(Batch.device_id==device.id,Batch.event_id==payload['event_id']))
    if receipt or old:
        previous=receipt.fingerprint if receipt else fingerprint(old.payload)
        if previous!=hashvalue:raise ValueError('Ereignis-ID mit anderem Inhalt.')
        return True,old is not None
    vehicle=db.get(Vehicle,device.vehicle_id);policy=rules(db,vehicle)['effective'];at=batch_at(payload,clock)
    kept=filtered_payload(payload,at,policy,kind,clock)
    db.add(Receipt(device_id=device.id,event_id=payload['event_id'],fingerprint=hashvalue,at=clock))
    if kept is not None:
        batch=Batch(device_id=device.id,event_id=payload['event_id'],payload=kept,received_at=clock);db.add(batch);db.flush()
        db.add(BatchClock(batch_id=batch.id,vehicle_id=vehicle.id,at=at,kind=kind))
    return False,kept is not None

def index_legacy(db,limit=500):
    rows=list(db.execute(select(Batch,Device).join(Device,Batch.device_id==Device.id).outerjoin(BatchClock,BatchClock.batch_id==Batch.id).where(BatchClock.batch_id==None).limit(limit)))
    for batch,device in rows:
        kind='teltonika' if device.name=='Teltonika direct' and batch.payload.get('status',{}).get('source')=='teltonika-direct' else 'sensor'
        db.add(BatchClock(batch_id=batch.id,vehicle_id=device.vehicle_id,at=batch_at(batch.payload,batch.received_at),kind=kind))
        old=db.scalar(select(Receipt).where(Receipt.device_id==device.id,Receipt.event_id==batch.event_id))
        if not old:db.add(Receipt(device_id=device.id,event_id=batch.event_id,fingerprint=fingerprint(batch.payload),at=batch.received_at))
        if kind=='teltonika':
            from .tracking import coordinates
            fp=fingerprint(batch.payload)
            if not db.scalar(select(TrackRecord.id).where(TrackRecord.vehicle_id==device.vehicle_id,TrackRecord.source=='teltonika',TrackRecord.fingerprint==fp)):
                for event in batch.payload.get('events',[]):
                    pos=event.get('position')
                    if not isinstance(pos,dict):continue
                    lat,lng=coordinates(pos.get('lat'),pos.get('lng'))
                    db.add(TrackRecord(vehicle_id=device.vehicle_id,source='teltonika',fingerprint=fp,at=batch_at(batch.payload,batch.received_at),lat=lat,lng=lng,speed=pos.get('speed'),gps_valid=pos.get('valid'),payload=[]));break
    db.flush();return len(rows)

def housekeeping(DB,clock=None):
    clock=clock or now();deleted={'gps_cache':0,'raw_packets':0,'sensors':0,'batches':0,'cache_days':0}
    with DB() as db:
        run=MaintenanceRun(kind='housekeeping',started_at=clock);db.add(run);db.commit();run_id=run.id
    try:
        while True:
            with DB() as db:
                n=index_legacy(db);db.commit()
            if n<500:break
        with DB() as db:vehicle_ids=list(db.scalars(select(Vehicle.id)))
        for identifier in vehicle_ids:
            with DB() as db:
                v=db.get(Vehicle,identifier);policy=rules(db,v)['effective']
                gps=cutoff(policy['gps_cache_days'],clock);raw=cutoff(policy['teltonika_raw_days'],clock);sensor=cutoff(policy['sensor_days'],clock)
                for model,bound,field in [(TrackRecord,gps,'gps_cache'),(RawPacket,raw,'raw_packets'),(ProviderSensor,sensor,'sensors'),(SensorSeen,sensor,'sensors'),(CacheDay,gps,'cache_days')]:
                    condition=[model.vehicle_id==identifier,(model.day if model is CacheDay else model.last_seen if model is SensorSeen else model.at)<bound]
                    if model is TrackRecord:condition.append(model.source=='gps')
                    deleted[field]+=db.execute(delete(model).where(*condition)).rowcount
                deleted['gps_cache']+=db.execute(delete(TrackRecord).where(TrackRecord.vehicle_id==identifier,TrackRecord.source!='gps',TrackRecord.at<raw)).rowcount
                db.commit()
            # Commit bounded batches: a large fleet must not accumulate all changed JSON in RAM.
            cursor=''
            while True:
                with DB() as db:
                    tracks=list(db.scalars(select(TrackRecord).where(TrackRecord.vehicle_id==identifier,TrackRecord.source=='gps',TrackRecord.at<sensor,TrackRecord.id>cursor).order_by(TrackRecord.id).limit(200)))
                    for track in tracks:
                        if len(track.payload)>=7 and track.payload[6]:p=list(track.payload);p[6]={};track.payload=p
                    if tracks:cursor=tracks[-1].id
                    db.commit()
                if len(tracks)<200:break
            with DB() as db:
                # Device status may contain measurements and must not outlive sensor history.
                for device in db.scalars(select(Device).where(Device.vehicle_id==identifier,Device.last_seen<sensor)):
                    device.status={k:val for k,val in device.status.items() if k=='access_revoked'}
                db.commit()
            last=''
            while True:
                with DB() as db:
                    rows=list(db.execute(select(Batch,BatchClock).join(BatchClock,BatchClock.batch_id==Batch.id).where(BatchClock.vehicle_id==identifier,BatchClock.batch_id>last).order_by(BatchClock.batch_id).limit(200)))
                    for batch,stamp in rows:
                        payload=filtered_payload(batch.payload,stamp.at,policy,stamp.kind,clock)
                        if payload is None:db.delete(stamp);db.delete(batch);deleted['batches']+=1
                        elif payload!=batch.payload:batch.payload=payload
                    if rows:last=rows[-1][1].batch_id
                    db.commit()
                if len(rows)<200:break
        with DB() as db:
            from .centrals import cleanup
            cleanup(db,clock)
            from .telemetry import cleanup as telemetry_cleanup
            telemetry_cleanup(db,clock)
            for model,field in [(Receipt,Receipt.at),(Audit,Audit.at),(MaintenanceRun,MaintenanceRun.started_at)]:db.execute(delete(model).where(field<cutoff(365,clock)))
            db.execute(delete(Session).where(Session.expires<clock));db.execute(delete(Challenge).where(Challenge.expires<clock))
            db.execute(delete(Job).where(Job.expires<cutoff(365,clock)))
            run=db.get(MaintenanceRun,run_id);run.ok=True;run.finished_at=now();run.result=deleted;db.commit()
        return deleted
    except Exception:
        with DB() as db:
            run=db.get(MaintenanceRun,run_id);run.finished_at=now();run.result={'error':'Housekeeping failed; inspect service logs'};db.commit()
        raise
