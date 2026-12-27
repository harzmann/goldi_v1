"""Per-vehicle provider identity, legacy migration and tracking activation intervals."""
import asyncio,copy,hashlib,ipaddress,socket,math
from datetime import datetime,timedelta
from urllib.parse import urlsplit,urlunsplit
from sqlalchemy import select,delete,func,insert,literal,exists
from fastapi import HTTPException
from .models import *
from .provider import GPSProvider,ProviderError,effective_mapping,sensor_definitions,DEFAULT_MAPPING
from . import retention,dashboard

def endpoint(value):
    try:
        u=urlsplit(value.strip())
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.port not in (None,443,8443):raise ValueError()
        host=u.hostname.encode('idna').decode().lower()
        if host=='localhost' or host.endswith(('.localhost','.local','.internal')):raise ValueError()
        try:
            if not ipaddress.ip_address(host).is_global:raise ValueError()
        except ValueError:
            if ':' in host or host.replace('.','').isdigit():raise
        return urlunsplit(('https',host+(':'+str(u.port) if u.port and u.port!=443 else ''),u.path.rstrip('/'),'',''))
    except Exception:raise HTTPException(422,'Öffentlichen HTTPS-Server ohne URL-Zugangsdaten eingeben (Port 443 oder 8443).') from None

async def safe_target(base):
    u=urlsplit(base)
    try:
        infos=await asyncio.get_running_loop().getaddrinfo(u.hostname,u.port or 443,type=socket.SOCK_STREAM)
        addresses=list(dict.fromkeys(r[4][0] for r in infos))
        if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):raise ValueError()
        address=addresses[0];address='['+address+']' if ':' in address else address
        host=u.hostname+(':'+str(u.port) if u.port and u.port!=443 else '')
        return urlunsplit(('https',address+(':'+str(u.port) if u.port else ''),u.path,'','')),host,u.hostname
    except Exception:raise ProviderError('HTTPS-Ziel nicht öffentlich erreichbar oder nicht zulässig.') from None

def active(db,vehicle_id):return db.scalar(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==vehicle_id,TelemetryConnection.tracking==True))
def primary(db,vehicle_id):return db.scalar(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==vehicle_id,TelemetryConnection.primary==True))
def sensor_id(c,key):return 'sensor:gps:'+('' if c.primary else c.id+'.')+key

def mapping(value):
    result=copy.deepcopy(value or DEFAULT_MAPPING)
    for key,cfg in effective_mapping(result).items():
        cfg.setdefault('own_widget',True);cfg.setdefault('companion',False);cfg.setdefault('energy',cfg.get('unit') in ('V','A','W','kWh','Ah') or key.startswith('tracker.supply'))
        cfg.setdefault('kind','binary' if cfg.get('unit')=='0/1' else 'number')
    return result

def connection_view(c):
    return dict(id=c.id,vehicle_id=c.vehicle_id,name=c.name,template=c.template,imei=c.imei,endpoint=c.endpoint,has_key=bool(c.secret or c.legacy),tracking=c.tracking,revision=c.revision,checked_at=c.checked_at,primary=c.primary,sensors=sensor_definitions(c.mapping))

def freeze_dashboard(db,v):
    if db.get(DashboardBaseline,v.id):return
    sensors=dashboard.catalog(db,v);widgets=[s['id'] for s in sensors if s['observed']]
    if v.source in ('gps_reference','hybrid'):widgets+=['map','history']
    if any(w.startswith('sensor:direct:') for w in widgets):widgets+=['energy']
    db.add(DashboardBaseline(vehicle_id=v.id,widgets=widgets))

class Service:
    def __init__(self,DB,box,cfg,legacy):self.DB=DB;self.box=box;self.cfg=cfg;self.legacy=legacy;self.clients={};self.provider_factory=lambda base,key:GPSProvider(base,key,safe=True)
    def ensure(self,db,v):
        if db.get(TelemetryVehicle,v.id):return
        db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update())
        if db.get(TelemetryVehicle,v.id):return
        freeze_dashboard(db,v);db.add(TelemetryVehicle(vehicle_id=v.id))
        if v.source not in ('gps_reference','hybrid'):db.flush();return
        c=TelemetryConnection(vehicle_id=v.id,name='GPS-Server.net',imei=v.imei,endpoint=self.cfg.gps_url.rstrip('/'),legacy=True,tracking=True,primary=True,mapping=mapping(v.mapping))
        db.add(c);db.flush();db.add(TelemetryInterval(connection_id=c.id,start=datetime(1970,1,1)))
        for model,kind in [(TrackRecord,'track'),(ProviderSensor,'sensor')]:
            q=select(literal(kind),model.id,literal(c.id)).where(model.vehicle_id==v.id,~exists(select(TelemetryOrigin.record_id).where(TelemetryOrigin.kind==kind,TelemetryOrigin.record_id==model.id)))
            if model is TrackRecord:q=q.where(model.source=='gps')
            db.execute(insert(TelemetryOrigin).from_select(['kind','record_id','connection_id'],q))
        db.execute(insert(TelemetryDay).from_select(['connection_id','day','synced_at','row_count'],select(literal(c.id),CacheDay.day,CacheDay.synced_at,CacheDay.row_count).where(CacheDay.vehicle_id==v.id)))
        db.flush()
    def initialize(self):
        with self.DB() as db:
            for v in db.scalars(select(Vehicle)):self.ensure(db,v)
            db.commit()
    def client(self,c):
        if c.legacy:return self.legacy
        if not c.secret:raise ProviderError('API-Key der Verbindung fehlt.')
        signature=(c.id,c.revision,hashlib.sha256(c.secret.encode()).hexdigest())
        if signature not in self.clients:
            if len(self.clients)>=16:self.clients.pop(next(iter(self.clients)))
            self.clients[signature]=self.provider_factory(c.endpoint,self.box.decrypt(c.secret.encode()).decode())
        return self.clients[signature]
    def activate(self,db,c,enabled):
        db.scalar(select(Vehicle).where(Vehicle.id==c.vehicle_id).with_for_update());db.refresh(c)
        if c.tracking==enabled:return
        at=now()
        if enabled:
            if not c.checked_at and not c.legacy:raise HTTPException(409,'Zuerst die Verbindung erfolgreich prüfen.')
            for previous in db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==c.vehicle_id,TelemetryConnection.tracking==True)):
                previous.tracking=False
                for period in db.scalars(select(TelemetryInterval).where(TelemetryInterval.connection_id==previous.id,TelemetryInterval.end==None)):period.end=at
            db.flush();c.tracking=True;db.add(TelemetryInterval(connection_id=c.id,start=at))
        else:
            c.tracking=False
            for period in db.scalars(select(TelemetryInterval).where(TelemetryInterval.connection_id==c.id,TelemetryInterval.end==None)):period.end=at
        c.revision+=1;db.flush()
    def own(self,db,identifier,user):
        c=db.get(TelemetryConnection,identifier);v=db.get(Vehicle,c.vehicle_id) if c else None
        if not v or user.role!='admin' and user.tenant_id!=v.tenant_id:raise HTTPException(404,'Verbindung nicht gefunden.')
        return c
    def sync_primary(self,db,v):
        c=primary(db,v.id)
        if c:c.mapping=mapping(v.mapping);c.revision+=1


def belongs(db,cid,at):
    return bool(at and db.scalar(select(TelemetryInterval.id).where(TelemetryInterval.connection_id==cid,TelemetryInterval.start<=at,(TelemetryInterval.end==None)|(TelemetryInterval.end>at)).limit(1)))

def cleanup(db,clock):
    for kind,model in [('track',TrackRecord),('sensor',ProviderSensor)]:
        db.execute(delete(TelemetryOrigin).where(TelemetryOrigin.kind==kind,~TelemetryOrigin.record_id.in_(select(model.id))))
    for v in db.scalars(select(Vehicle)):
        ids=select(TelemetryConnection.id).where(TelemetryConnection.vehicle_id==v.id)
        db.execute(delete(TelemetryDay).where(TelemetryDay.connection_id.in_(ids),TelemetryDay.day<retention.cutoff(retention.rules(db,v)['effective']['gps_cache_days'],clock)))

async def sync_cache(service,max_days=12,clock=None):
    from .provider import metrics
    clock=clock or now();today=clock.replace(hour=0,minute=0,second=0,microsecond=0);result={'days':0,'rows':0,'errors':0};attempts=0
    with service.DB() as db:connections=list(db.scalars(select(TelemetryConnection).order_by(TelemetryConnection.created_at)))
    for c in connections:
        with service.DB() as db:
            v=db.get(Vehicle,c.vehicle_id);policy=retention.rules(db,v)['effective'];first=retention.cutoff(policy['gps_cache_days'],clock)
            completed={d.day:d.synced_at for d in db.scalars(select(TelemetryDay).where(TelemetryDay.connection_id==c.id,TelemetryDay.day>=first))}
        for offset in range(policy['gps_cache_days']):
            day=today-timedelta(days=offset)
            if day in completed and (offset>=2 or completed[day]>clock-timedelta(minutes=14)):continue
            if attempts>=max_days:return result
            attempts+=1;end=min(day+timedelta(days=1)-timedelta(seconds=1),clock)
            try:rows=await service.client(c).messages(c.imei,day,end)
            except ProviderError:result['errors']+=1;continue
            with service.DB() as db:
                current=db.get(TelemetryConnection,c.id)
                if current.revision!=c.revision:continue
                v=db.get(Vehicle,c.vehicle_id);policy=retention.rules(db,v)['effective'];gpsbound=retention.cutoff(policy['gps_cache_days'],clock);sensorbound=retention.cutoff(policy['sensor_days'],clock)
                for row in rows:
                    at=retention.utc(row[0])
                    if not at or not day<=at<=end or at<gpsbound:continue
                    fp=retention.fingerprint([c.id,row]);legacy_fp=retention.fingerprint(row)
                    track=db.scalar(select(TrackRecord).join(TelemetryOrigin,(TelemetryOrigin.record_id==TrackRecord.id)&(TelemetryOrigin.kind=='track')).where(TrackRecord.vehicle_id==v.id,TrackRecord.source=='gps',TrackRecord.fingerprint.in_([fp,legacy_fp]),TelemetryOrigin.connection_id==c.id))
                    if not track:
                        from .tracking import coordinates
                        lat,lng=coordinates(row[1],row[2]);payload=list(row[:7]);payload[6]=row[6] if at>=sensorbound else {}
                        # Coordinates may be cached, but projection always enforces the active intervals.
                        speed=None
                        try:speed=float(row[5]);speed=speed if math.isfinite(speed) else None
                        except (ValueError,TypeError):pass
                        track=TrackRecord(vehicle_id=v.id,source='gps',fingerprint=fp,at=at,lat=lat,lng=lng,speed=speed,gps_valid=None if row[6].get('loc_valid') is None else str(row[6]['loc_valid'])=='1',payload=payload);db.add(track);db.flush();db.add(TelemetryOrigin(kind='track',record_id=track.id,connection_id=c.id))
                    if at>=sensorbound and not db.scalar(select(ProviderSensor.id).join(TelemetryOrigin,(TelemetryOrigin.record_id==ProviderSensor.id)&(TelemetryOrigin.kind=='sensor')).where(ProviderSensor.vehicle_id==v.id,ProviderSensor.fingerprint.in_([fp,legacy_fp]),TelemetryOrigin.connection_id==c.id)):
                        sample=ProviderSensor(vehicle_id=v.id,fingerprint=fp,at=at,metrics=metrics(row[6],c.mapping));db.add(sample);db.flush();db.add(TelemetryOrigin(kind='sensor',record_id=sample.id,connection_id=c.id))
                check=db.get(TelemetryDay,(c.id,day))
                if not check:check=TelemetryDay(connection_id=c.id,day=day);db.add(check)
                check.synced_at=clock;check.row_count=len(rows);db.commit()
            result['days']+=1;result['rows']+=len(rows)
            await asyncio.sleep(.1)
    return result
