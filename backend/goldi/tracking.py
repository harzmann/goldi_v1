"""Checkpointed daily provider cache and tenant-scoped route projection."""
import asyncio,math
from datetime import timedelta
from sqlalchemy import select
from .models import *
from .retention import rules,cutoff,utc,fingerprint
from .provider import metrics,ProviderError

def coordinates(lat,lng):
    try:
        lat,lng=float(lat),float(lng)
        if math.isfinite(lat) and math.isfinite(lng) and -90<=lat<=90 and -180<=lng<=180 and (lat!=0 or lng!=0):return lat,lng
    except (ValueError,TypeError):pass
    return None,None

async def sync_cache(DB,provider,max_days=12,clock=None):
    clock=clock or now();today=clock.replace(hour=0,minute=0,second=0,microsecond=0)
    result={'days':0,'rows':0,'errors':0};attempts=0
    with DB() as db:identifiers=list(db.scalars(select(Vehicle.id).where(Vehicle.source.in_(['gps_reference','hybrid']))))
    for identifier in identifiers:
        with DB() as db:
            v=db.get(Vehicle,identifier);policy=rules(db,v)['effective'];first=cutoff(policy['gps_cache_days'],clock)
            completed={d.day:d.synced_at for d in db.scalars(select(CacheDay).where(CacheDay.vehicle_id==identifier,CacheDay.day>=first))}
        for offset in range(policy['gps_cache_days']):
            day=today-timedelta(days=offset)
            # Recent two days refresh; immutable older days resume from checkpoints.
            if day in completed and (offset>=2 or completed[day]>clock-timedelta(minutes=14)):continue
            if attempts>=max_days:return result
            attempts+=1
            end=min(day+timedelta(days=1)-timedelta(seconds=1),clock)
            try:rows=await provider.messages(v.imei,day,end)
            except ProviderError:result['errors']+=1;continue
            with DB() as db:
                # Read policy again: a concurrent shortening cannot repopulate expired data.
                policy=rules(db,db.get(Vehicle,identifier))['effective']
                gpsbound=cutoff(policy['gps_cache_days'],clock);sensorbound=cutoff(policy['sensor_days'],clock)
                observed={}
                for row in rows:
                    at=utc(row[0])
                    if not at or not day<=at<=end or at<gpsbound:continue
                    fp=fingerprint(row)
                    if not db.scalar(select(TrackRecord.id).where(TrackRecord.vehicle_id==identifier,TrackRecord.source=='gps',TrackRecord.fingerprint==fp)):
                        lat,lng=coordinates(row[1],row[2]);valid=row[6].get('loc_valid')
                        payload=list(row[:7]);payload[6]=row[6] if at>=sensorbound else {}
                        try:speed=float(row[5]);speed=speed if math.isfinite(speed) else None
                        except (TypeError,ValueError):speed=None
                        db.add(TrackRecord(vehicle_id=identifier,source='gps',fingerprint=fp,at=at,lat=lat,lng=lng,speed=speed,gps_valid=None if valid is None else str(valid)=='1',payload=payload))
                    if at>=sensorbound and not db.scalar(select(ProviderSensor.id).where(ProviderSensor.vehicle_id==identifier,ProviderSensor.fingerprint==fp)):
                        # Labels are applied at read time, allowing later renaming.
                        values=metrics(row[6],v.mapping)
                        for item in values.values():item.pop('label',None)
                        db.add(ProviderSensor(vehicle_id=identifier,fingerprint=fp,at=at,metrics=values))
                    if at>=sensorbound:
                        from .dashboard import provider_values,numeric
                        for key,value in provider_values({'at':at.isoformat()+'Z','metrics':metrics(row[6],v.mapping)}).items():
                            if numeric(value.get('value')) and value.get('quality')=='valid' and (key not in observed or value['at']>observed[key]['at']):observed[key]=value
                from .dashboard import observe
                observe(db,v,observed)
                if day>=gpsbound:
                    checkpoint=db.scalar(select(CacheDay).where(CacheDay.vehicle_id==identifier,CacheDay.day==day))
                    if not checkpoint:checkpoint=CacheDay(vehicle_id=identifier,day=day);db.add(checkpoint)
                    checkpoint.synced_at=clock;checkpoint.row_count=len(rows)
                db.commit()
            result['days']+=1;result['rows']+=len(rows)
            await asyncio.sleep(.3)
    return result

def distance(a,b):
    lat1,lat2=math.radians(a.lat),math.radians(b.lat)
    dlat=lat2-lat1;dlng=math.radians(b.lng-a.lng)
    return 6371*2*math.asin(min(1,math.sqrt(math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlng/2)**2)))

def route(db,v,start,end,clock=None):
    clock=clock or now();policy=rules(db,v)['effective']
    clauses=[TrackRecord.vehicle_id==v.id,TrackRecord.at>=start,TrackRecord.at<=end]
    clauses.append(((TrackRecord.source=='gps') & (TrackRecord.at>=cutoff(policy['gps_cache_days'],clock)))|((TrackRecord.source!='gps') & (TrackRecord.at>=cutoff(policy['teltonika_raw_days'],clock))))
    configured=db.get(TelemetryVehicle,v.id) is not None
    if configured:
        from .telemetry import active
        if not active(db,v.id):return {'segments':[],'points':0,'records':0,'unconfirmed_points':0,'distance_km':0,'approximate':True,'coverage':{'completed_days':0,'expected_days':0,'latest_sync':None},'retention':policy,'start':start,'end':end,'display_stride':1}
        periods={}
        for period,c in db.execute(select(TelemetryInterval,TelemetryConnection).join(TelemetryConnection,TelemetryConnection.id==TelemetryInterval.connection_id).where(TelemetryConnection.vehicle_id==v.id)):
            periods.setdefault(c.id,[]).append((period,c.name))
        rows=[]
        candidates=db.execute(select(TrackRecord,TelemetryOrigin.connection_id,TelemetryInterval.id,TelemetryConnection.name).join(TelemetryOrigin,(TelemetryOrigin.record_id==TrackRecord.id)&(TelemetryOrigin.kind=='track')).join(TelemetryInterval,(TelemetryInterval.connection_id==TelemetryOrigin.connection_id)&(TelemetryInterval.start<=TrackRecord.at)&((TelemetryInterval.end==None)|(TelemetryInterval.end>TrackRecord.at))).join(TelemetryConnection,TelemetryConnection.id==TelemetryOrigin.connection_id).where(*clauses,TelemetryConnection.vehicle_id==v.id).order_by(TrackRecord.at,TrackRecord.id).limit(50001))
        for row,cid,period_id,name in candidates:
            row._origin=period_id;row._source_name=name;row._connection_id=cid;rows.append(row)
    else:
        if v.source=='gps_reference':clauses.append(TrackRecord.source=='gps')
        if v.source=='direct':clauses.append(TrackRecord.source!='gps')
        rows=list(db.scalars(select(TrackRecord).where(*clauses).order_by(TrackRecord.at,TrackRecord.source).limit(50001)))
        if v.source=='hybrid':
            provider_days={r.at.date() for r in rows if r.source=='gps'}
            rows=[r for r in rows if r.source=='gps' or r.at.date() not in provider_days]
    if len(rows)>50000:raise ValueError('Zu viele Positionen. Bitte einen kürzeren Zeitraum auswählen.')
    segments=[];segment=[];previous=None;km=0;valid=0;unconfirmed=0
    for row in rows:
        usable=row.lat is not None and row.lng is not None and row.gps_valid is not False
        gap=not usable or previous is None or getattr(previous,'_origin',previous.source)!=getattr(row,'_origin',row.source)
        if usable and previous:
            seconds=(row.at-previous.at).total_seconds();d=distance(previous,row)
            gap=gap or seconds<=0 or seconds>1800 or d>max(.3,seconds/3600*200)
            if not gap:km+=d
        if gap and segment:segments.append(segment);segment=[]
        if usable:
            valid+=1;unconfirmed+=row.gps_valid is None
            segment.append({'at':row.at.isoformat()+'Z','lat':row.lat,'lng':row.lng,'speed':row.speed,'source':row.source,'source_name':getattr(row,'_source_name',row.source),'connection_id':getattr(row,'_connection_id',None),'gps_valid':row.gps_valid})
            previous=row
        else:previous=None
    if segment:segments.append(segment)
    # Bound browser rendering while preserving the start/end of each gap-separated section.
    stride=max(1,math.ceil(valid/10000))
    segments=[s if len(s)<3 else [s[0]]+s[1:-1:stride]+[s[-1]] for s in segments]
    first=max(start.replace(hour=0,minute=0,second=0,microsecond=0),cutoff(policy['gps_cache_days'],clock))
    last=min(end,clock).replace(hour=0,minute=0,second=0,microsecond=0)
    expected=max(0,(last-first).days+1) if configured or v.source!='direct' else 0
    done=list(db.scalars(select(CacheDay).where(CacheDay.vehicle_id==v.id,CacheDay.day>=first,CacheDay.day<=last)))
    if configured:
        ids=select(TelemetryConnection.id).where(TelemetryConnection.vehicle_id==v.id)
        days=list(db.scalars(select(TelemetryDay).where(TelemetryDay.connection_id.in_(ids),TelemetryDay.day>=first,TelemetryDay.day<=last)))
        done=[];by_day={}
        for day in days:by_day.setdefault(day.day,[]).append(day)
        cursor=first
        while cursor<=last:
            required={cid for cid,ps in periods.items() if any(period.start<cursor+timedelta(days=1) and (period.end is None or period.end>cursor) for period,name in ps)}
            found=by_day.get(cursor,[])
            if required and required<={d.connection_id for d in found}:done.append(max(found,key=lambda d:d.synced_at))
            cursor+=timedelta(days=1)
    return {'segments':segments,'points':valid,'records':len(rows),'unconfirmed_points':unconfirmed,'distance_km':round(km,2),'approximate':True,'coverage':{'completed_days':len(done),'expected_days':expected,'latest_sync':max((d.synced_at for d in done),default=None)},'retention':policy,'start':start,'end':end,'display_stride':stride}
