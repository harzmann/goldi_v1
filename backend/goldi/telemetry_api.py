"""Telemetry connection management and unified, source-aware vehicle projections."""
import asyncio,copy,json,re
from types import SimpleNamespace
from datetime import datetime,timedelta
from typing import Literal
from fastapi import Depends,HTTPException,Query
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select
from .models import *
from . import telemetry as t,retention,central_config as cc,centrals,dashboard,companion,sensor_management,tracking,regional
from .provider import ProviderError,sensor_definitions,effective_mapping,metrics,DEFAULT_MAPPING
from .regional import LocalRange

class Input(BaseModel):model_config=ConfigDict(extra='forbid')
class ConnectionInput(Input):
    vehicle_id:str
    name:str=Field(min_length=1,max_length=100)
    template:Literal['gps-server']='gps-server'
    imei:str=Field(pattern=r'^\d{15}$')
    endpoint:str=Field(min_length=8,max_length=300)
    api_key:str|None=Field(default=None,min_length=1,max_length=250)
class Toggle(Input):active:bool
class Widgets(Input):widgets:list[str]=Field(max_length=50)
GEO_PARAMETERS={'lat','lng','lon','latitude','longitude','altitude','angle','speed','io24','address','position'}

def allowed_mapping(c):
    m={k:copy.deepcopy(v) for k,v in c.mapping.items() if k=='_goldi_config' or any(v.get(flag,flag=='own_widget') for flag in ('own_widget','companion','energy'))}
    m.setdefault('_goldi_config',{'version':1})
    if not c.tracking:
        m={k:v for k,v in m.items() if k=='_goldi_config' or str(v.get('parameter','')).lower() not in GEO_PARAMETERS}
        m.setdefault('_goldi_config',{'version':1})
    return m

def definitions(service,db,v):
    result=[]
    for c in db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.created_at)):
        for s in sensor_definitions(allowed_mapping(c)):
            result.append({**s,'id':t.sensor_id(c,s['key']),'source':c.name,'source_type':'gps-server','source_group_id':'gps:'+c.id,'source_group_label':'GPS-Server.net · '+c.name,'device_group_id':c.imei,'device_group_label':'Tracker · IMEI '+c.imei,'source_label':'GPS-Server.net · '+c.name+' · IMEI '+c.imei,'own_widget':s['own_widget'],'observed':False,'last_seen':None})
    for d,state in db.execute(select(Device,CentralState).join(CentralState,CentralState.device_id==Device.id).where(Device.vehicle_id==v.id,CentralState.state!='archived')):
        try:config=json.loads(service.box.decrypt((state.desired_config or d.config).encode())) if state.desired_config or d.config else {}
        except Exception:continue
        for row in cc.normalize(config)['devices']:
            if not row.get('enabled',True):continue
            template=row['template'];group='victron' if template.startswith('victron-') else 'eye' if template=='teltonika-eye' else 'beacon' if template=='ibeacon' else 'bthome'
            fields={'shelly-ht-zb':['temperature_c','humidity_percent','battery_percent','rssi_dbm'],'shelly-door-zb':['contact_open','rotation_degrees','battery_percent','rssi_dbm'],'teltonika-eye':['temperature_c','humidity_percent','battery_mv','magnet','moving','low_battery'],'ibeacon':['rssi_dbm'],'victron-shunt':['voltage_v','current_a','soc_percent'],'victron-bmv':['voltage_v','current_a','soc_percent'],'victron-solar':['voltage_v','current_a','pv_power_w','yield_today_kwh'],'victron-orion':['input_voltage_v','output_voltage_v']}.get(template,[])
            extra={'battery_mv':('Batteriespannung','mV'),'magnet':('Kontakt',''),'moving':('Bewegung',''),'low_battery':('Batterie schwach','')}
            for field in fields:
                title,unit=dashboard.FIELDS.get(field,extra.get(field,('Messwert','')))
                binary=field in ('contact_open','magnet','moving','low_battery')
                identifier=f"sensor:direct:{d.id}:{group}:{row['id']}.{field}"
                result.append(dict(id=identifier,key=field,label=row['name']+' · '+title,source=d.name,source_type='bluetooth',source_group_id='bluetooth:'+d.id,source_group_label='Bluetooth · '+d.name+' ('+d.id[:8]+')',device_group_id=row['id'],device_group_label=row['name']+' · '+(row.get('mac') or row.get('uuid','')),source_label='Bluetooth · '+d.name+' ('+d.id[:8]+') · '+row['name']+' · '+(row.get('mac') or row.get('uuid',''))+' · '+('Aktive Zentrale' if state.state=='active' else 'Reserve-Zentrale'),unit=unit,kind='binary' if binary else 'number',on_label='Offen' if field=='contact_open' else 'Ein',off_label='Geschlossen' if field=='contact_open' else 'Aus',own_widget=group!='victron',companion=False,energy=group=='victron',observed=False,last_seen=None))
    for s in result:
        seen=db.get(SensorSeen,(v.id,s['id']))
        if seen:s['observed']=seen.last_seen>=retention.cutoff(retention.rules(db,v)['effective']['sensor_days']);s['last_seen']=seen.last_seen
    return result

def dashboard_config(service,db,v,user):
    defs=definitions(service,db,v);own=[s for s in defs if s['own_widget']];available=['history','energy']+(['map'] if t.active(db,v.id) else [])
    allowed=set(available)|{s['id'] for s in own};saved=db.get(DashboardPreference,(user.id,v.id));base=db.get(DashboardBaseline,v.id)
    widgets=saved.widgets if saved else base.widgets if base else []
    return {'widgets':[w for w in widgets if w in allowed],'automatic':False,'sensors':own,'available_widgets':available,'tracking_enabled':bool(t.active(db,v.id))}

def sanitize_direct(direct,defs):
    # Device position payloads must not bypass the configured tracking source.
    for d in direct:
        if d.get('latest'):
            d['latest']=copy.deepcopy(d['latest']);d['latest']['events']=[];
            permitted={}
            for definition in defs:
                prefix='sensor:direct:'+d['id']+':'
                if definition['id'].startswith(prefix):
                    key,_,field=definition['id'][len(prefix):].rpartition('.');permitted.setdefault(key,set()).add(field)
            d['latest']['metrics']={key:{field:val for field,val in value.items() if field in permitted[key] or field in ('source','name','received_at','received_uptime_ms','quality','stale_after_s')} for key,value in d['latest'].get('metrics',{}).items() if key in permitted and isinstance(value,dict)}
            d['latest']['status']={k:v for k,v in d['latest'].get('status',{}).items() if k in ('firmware','queue_depth','queue_full','queue_corrupt','wifi_rssi','free_heap','access_revoked')}
    return direct

async def latest_data(service,db,v,user):
    service.ensure(db,v);connections=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.id)));current=t.active(db,v.id);revision=tuple((c.id,c.revision) for c in connections)
    raw={};errors=[]
    async def load(c):
        try:raw[c.id]=await asyncio.wait_for(service.client(c).latest(c.imei,allowed_mapping(c)),15)
        except ProviderError as exc:errors.append(c.name+': '+str(exc))
        except asyncio.TimeoutError:errors.append(c.name+': Zeitüberschreitung beim Anbieterabruf.')
    await asyncio.gather(*(load(c) for c in connections))
    # A slow provider response cannot resurrect a just-disabled source or changed key/mapping.
    db.expire_all();fresh=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.id)))
    if tuple((c.id,c.revision) for c in fresh)!=revision:raise HTTPException(409,'Konfiguration wurde geändert. Daten erneut laden.')
    values={};combined={};bound=retention.cutoff(retention.rules(db,v)['effective']['sensor_days'])
    for c in fresh:
        data=raw.get(c.id,{})
        for key,value in data.get('metrics',{}).items():
            value={**value,'at':data.get('at'),'source':c.name};stamp=retention.utc(data.get('at'))
            if not stamp or stamp<bound:value['value']=None;value['quality']='unavailable'
            identifier=t.sensor_id(c,key);values[identifier]=value;combined[identifier.removeprefix('sensor:gps:')]=value
    direct=[]
    for d in db.scalars(select(Device).where(Device.vehicle_id==v.id)):
        state=centrals.state_for(db,d)
        if state and state.state!='active':continue
        batch=db.scalar(select(Batch).where(Batch.device_id==d.id).order_by(Batch.received_at.desc()).limit(1))
        direct.append(dict(id=d.id,name=d.name,last_seen=d.last_seen,status=d.status,latest=retention.filtered_payload(batch.payload,retention.batch_at(batch.payload,batch.received_at),retention.rules(db,v)['effective'],'sensor') if batch else None))
    values.update(dashboard.direct_values(direct));defs=definitions(service,db,v);valid_ids={s['id'] for s in defs if s['own_widget'] or s['companion'] or s['energy']};values={k:val for k,val in values.items() if k in valid_ids}
    dashboard.observe(db,v,values)
    for s in defs:
        value=values.get(s['id']);s['observed']=s['observed'] or bool(value and value.get('quality')=='valid' and value.get('value') is not None)
    selected=current or next((c for c in fresh if c.primary),None);data=copy.deepcopy(raw.get(selected.id)) if selected else None
    summary=None;presentation=db.get(VehiclePresentation,v.id)
    if data:
        if not current:data['location']=None;data['speed']=None
        try:summary=await asyncio.wait_for(companion.summary(service.client(selected) if current else None,data,presentation.settings if presentation else {}),12)
        except asyncio.TimeoutError:
            summary=await companion.summary(None,data,{})
            summary['context_error']=True
        if not current:
            for key in ('location','address','nearest_marker','nearest_zone','position_at','altitude_m','angle_deg','speed_kmh'):summary[key]=None
        data['parameters']={};data['metrics']=combined
        if not current:data.pop('details',None)
    elif combined:data={'metrics':combined,'at':None}
    # Recheck after address lookup as well.
    db.expire_all()
    if tuple((c.id,c.revision) for c in db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.id)))!=revision:raise HTTPException(409,'Konfiguration wurde geändert. Daten erneut laden.')
    def projection(destination):
        return [{**s,**values.get(s['id'],{'value':None,'quality':'unavailable'}),'id':s['id'],'label':s['label']} for s in defs if s.get(destination)]
    if summary:summary['sensors']=projection('companion');summary['tracker_imei']=selected.imei if selected else None
    else:summary={'sensors':projection('companion')}
    config=dashboard_config(service,db,v,user);db.commit()
    return dict(vehicle={'id':v.id,'name':v.name,'imei':v.imei,'source':v.source,'tracking_enabled':bool(current)},provider=data,provider_error='; '.join(errors) or None,devices=sanitize_direct(direct,defs),sensor_values=values,energy_values=projection('energy'),dashboard=config,companion=summary,tracking_enabled=bool(current))

async def history_data(service,db,v,hours):
    service.ensure(db,v);connections=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.id)));revisions=tuple((c.id,c.revision) for c in connections);result=[];errors=[];bound=max(now()-timedelta(hours=hours),retention.cutoff(retention.rules(db,v)['effective']['sensor_days']))
    for c in connections:
        samples=list(db.scalars(select(ProviderSensor).join(TelemetryOrigin,(TelemetryOrigin.record_id==ProviderSensor.id)&(TelemetryOrigin.kind=='sensor')).where(TelemetryOrigin.connection_id==c.id,ProviderSensor.at>=bound).order_by(ProviderSensor.at).limit(10000)))
        if samples:
            proxy=SimpleNamespace(id=v.id,tenant_id=v.tenant_id,mapping=allowed_mapping(c));rows=sensor_management.cached_history(db,proxy,samples)
        else:
            try:rows=await service.client(c).history(c.imei,allowed_mapping(c),hours)
            except ProviderError as exc:errors.append(c.name+': '+str(exc));rows=[]
        for row in rows:
            if (retention.utc(row.get('at')) or datetime.min)<bound:continue
            result.append({'at':retention.utc(row['at']).isoformat()+'Z','metrics':{t.sensor_id(c,k).removeprefix('sensor:gps:'):value for k,value in row.get('metrics',{}).items()}})
    defs=definitions(service,db,v);allowed_ids={d['id'] for d in defs if d['own_widget'] or d['companion'] or d['energy']}
    direct=[]
    for batch,d in db.execute(select(Batch,Device).join(Device,Batch.device_id==Device.id).where(Device.vehicle_id==v.id,Batch.received_at>=bound).order_by(Batch.received_at).limit(10000)):
        at=retention.batch_at(batch.payload,batch.received_at)
        if at<bound:continue
        payload=retention.filtered_payload(batch.payload,at,retention.rules(db,v)['effective'],'sensor');payload['events']=[]
        entry=dict(id=d.id,latest=payload);sanitize_direct([entry],defs);direct.append(dict(event_id=batch.event_id,received_at=batch.received_at,device_id=d.id,payload=entry['latest']))
    defs=definitions(service,db,v);energy={s['id']:s for s in defs if s['energy']};energy_rows=[]
    for row in result:
        energy_rows.append({'at':row['at'],'metrics':{'sensor:gps:'+k:val for k,val in row['metrics'].items() if 'sensor:gps:'+k in energy}})
    for row in direct:
        for key,value in row['payload'].get('metrics',{}).items():
            if not isinstance(value,dict):continue
            stamp=value.get('received_at') or row['payload'].get('measured_at')
            if not stamp:continue
            vals={}
            for field,(title,unit) in dashboard.FIELDS.items():
                identifier=f"sensor:direct:{row['device_id']}:{key}.{field}"
                if identifier in energy and isinstance(value.get(field),(int,float)):vals[identifier]={'value':value[field],'unit':unit}
            if vals:energy_rows.append({'at':stamp,'metrics':vals})
    db.expire_all()
    if tuple((c.id,c.revision) for c in db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.id)))!=revisions:raise HTTPException(409,'Konfiguration wurde geändert. Daten erneut laden.')
    return dict(source=v.source,provider=sorted(result,key=lambda r:r['at']),provider_error='; '.join(errors) or None,direct=direct,energy=sorted(energy_rows,key=lambda r:r['at']),direct_truncated=len(direct)>=10000,raw_history_stored=True)


def register(app,service,session_context,vehicle_for,vehicle_view,audit,SensorManagement,build_mapping):
    DB=service.DB
    def fresh(ctx=Depends(session_context)):
        if (now()-ctx[1].authenticated).total_seconds()>600:raise HTTPException(403,'Für diese Aktion erneut mit 2FA anmelden.')
        return ctx
    @app.get('/api/telemetry-templates')
    def templates(ctx=Depends(session_context)):return [{'id':'gps-server','name':'GPS-Server.net','fields':['imei','endpoint','api_key']}]
    @app.get('/api/telemetry')
    def connections(vehicle_id:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,vehicle_id,ctx[0]);service.ensure(db,v);rows=[t.connection_view(c) for c in db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id).order_by(TelemetryConnection.created_at))];db.commit();return rows
    def save(db,data,user,c=None):
        v=vehicle_for(db,data.vehicle_id,user);service.ensure(db,v);db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update())
        url=t.endpoint(data.endpoint);name=data.name.strip()
        if not name or any(ord(ch)<32 for ch in name):raise HTTPException(422,'Bezeichnung ungültig.')
        if c and c.vehicle_id!=v.id:raise HTTPException(422,'Fahrzeugzuordnung kann nicht verändert werden.')
        if c and (url!=c.endpoint or data.imei!=c.imei):raise HTTPException(409,'Für einen anderen Server oder Tracker eine neue Verbindung anlegen; bisherige Historie bleibt ihrer Quelle zugeordnet.')
        if not c:
            if len(list(db.scalars(select(TelemetryConnection.id).where(TelemetryConnection.vehicle_id==v.id))))>=8:raise HTTPException(409,'Im Pilot sind höchstens acht Telematikverbindungen pro Fahrzeug vorgesehen.')
            if not data.api_key:raise HTTPException(422,'API-Key fehlt.')
            if db.scalar(select(TelemetryConnection.id).where(TelemetryConnection.vehicle_id==v.id,TelemetryConnection.endpoint==url,TelemetryConnection.imei==data.imei)):raise HTTPException(409,'Diese Verbindung ist bereits vorhanden.')
            c=TelemetryConnection(vehicle_id=v.id,name=name,imei=data.imei,endpoint=url,primary=not bool(t.primary(db,v.id)),mapping=t.mapping(copy.deepcopy(DEFAULT_MAPPING)));db.add(c)
            if v.source=='direct':v.source='hybrid' if db.scalar(select(Device.id).where(Device.vehicle_id==v.id).limit(1)) else 'gps_reference'
        c.name=name
        if data.api_key:c.secret=service.box.encrypt(data.api_key.encode()).decode();c.legacy=False;c.checked_at=None
        c.revision=(c.revision or 0)+1;db.flush();audit(db,user,'telemetry.save',c.id);value=t.connection_view(c);db.commit();return value
    @app.post('/api/telemetry')
    def create(data:ConnectionInput,ctx=Depends(fresh)):
        with DB() as db:return save(db,data,ctx[0])
    @app.put('/api/telemetry/{identifier}')
    def edit(identifier:str,data:ConnectionInput,ctx=Depends(fresh)):
        with DB() as db:return save(db,data,ctx[0],service.own(db,identifier,ctx[0]))
    @app.post('/api/telemetry/{identifier}/check')
    async def check(identifier:str,ctx=Depends(fresh)):
        with DB() as db:
            c=service.own(db,identifier,ctx[0]);revision=c.revision
            try:data=await service.client(c).latest(c.imei,c.mapping)
            except ProviderError as exc:raise HTTPException(422,str(exc)) from None
            db.refresh(c)
            if revision!=c.revision:raise HTTPException(409,'Verbindung wurde zwischenzeitlich geändert.')
            c.checked_at=now();audit(db,ctx[0],'telemetry.check',c.id);db.commit();return {'ok':True,'provider_name':data.get('provider_name'),'at':data.get('at')}
    @app.put('/api/telemetry/{identifier}/tracking')
    def activate(identifier:str,data:Toggle,ctx=Depends(fresh)):
        with DB() as db:
            c=service.own(db,identifier,ctx[0]);service.activate(db,c,data.active);audit(db,ctx[0],'telemetry.tracking',c.id);value=t.connection_view(c);db.commit();return value
    @app.get('/api/telemetry/{identifier}/sensors')
    async def sensors(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            c=service.own(db,identifier,ctx[0]);parameters={};error=None
            try:parameters=(await service.client(c).latest(c.imei,c.mapping)).get('parameters',{})
            except ProviderError as exc:error=str(exc)
            return {'sensors':sensor_definitions(c.mapping),'parameters':[{'parameter':key,'raw':str(val)[:100]} for key,val in sorted(parameters.items()) if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',key)],'presets':sensor_management.presets(),'provider_error':error}
    @app.put('/api/telemetry/{identifier}/sensors')
    def save_sensors(identifier:str,data:SensorManagement,ctx=Depends(fresh)):
        with DB() as db:
            c=service.own(db,identifier,ctx[0]);db.scalar(select(Vehicle).where(Vehicle.id==c.vehicle_id).with_for_update());c.mapping={'_goldi_config':{'version':1},**build_mapping(data.sensors)};c.revision+=1
            if c.primary:db.get(Vehicle,c.vehicle_id).mapping=c.mapping
            audit(db,ctx[0],'telemetry.sensors',c.id);value=t.connection_view(c);db.commit();return value
    @app.get('/api/vehicles/{identifier}/latest')
    async def latest(identifier:str,ctx=Depends(session_context)):
        with DB() as db:return await latest_data(service,db,vehicle_for(db,identifier,ctx[0]),ctx[0])
    @app.get('/api/vehicles/{identifier}/history')
    async def history(identifier:str,hours:int=Query(default=24,ge=1,le=168),ctx=Depends(session_context)):
        with DB() as db:return await history_data(service,db,vehicle_for(db,identifier,ctx[0]),hours)
    @app.get('/api/vehicles/positions')
    async def positions(ctx=Depends(session_context)):
        result=[]
        with DB() as db:
            q=select(Vehicle)
            if ctx[0].role!='admin':q=q.where(Vehicle.tenant_id==ctx[0].tenant_id)
            for v in db.scalars(q):
                service.ensure(db,v);c=t.active(db,v.id);location=None;error=None
                if c:
                    revision=c.revision
                    try:location=(await service.client(c).locations([c.imei])).get(c.imei)
                    except ProviderError as exc:error=str(exc)
                    db.refresh(c)
                    if not c.tracking or revision!=c.revision:location=None
                result.append({'vehicle_id':v.id,'location':location,'error':error,'tracking_enabled':bool(c and c.tracking)})
            db.commit()
        return {'positions':result}
    @app.get('/api/vehicles/{identifier}/dashboard')
    def get_dashboard(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);service.ensure(db,v);result=dashboard_config(service,db,v,ctx[0]);db.commit();return result
    @app.put('/api/vehicles/{identifier}/dashboard')
    def save_dashboard(identifier:str,data:Widgets,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);config=dashboard_config(service,db,v,ctx[0]);allowed=set(config['available_widgets'])|{s['id'] for s in config['sensors']}
            if len(set(data.widgets))!=len(data.widgets) or any(w not in allowed for w in data.widgets):raise HTTPException(422,'Unbekannte oder nicht freigegebene Widgets.')
            row=db.get(DashboardPreference,(ctx[0].id,v.id))
            if not row:row=DashboardPreference(user_id=ctx[0].id,vehicle_id=v.id);db.add(row)
            row.widgets=data.widgets;audit(db,ctx[0],'dashboard.configure',v.id);db.commit();return dashboard_config(service,db,v,ctx[0])
    @app.delete('/api/vehicles/{identifier}/dashboard')
    def reset(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);row=db.get(DashboardPreference,(ctx[0].id,v.id))
            if row:db.delete(row);db.commit()
            return dashboard_config(service,db,v,ctx[0])
    @app.get('/api/vehicles/{identifier}/tracking')
    def route(identifier:str,start:str,end:str,ctx=Depends(session_context)):
        begin=retention.utc(start);end=retention.utc(end)
        if not begin or not end or begin>end or begin<retention.cutoff(365) or end>now()+timedelta(minutes=5):raise HTTPException(422,'UTC-Zeitraum innerhalb der letzten 365 Kalendertage auswählen.')
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);require_tracking(db,v)
            try:return tracking.route(db,v,begin,end)
            except ValueError as exc:raise HTTPException(422,str(exc))
    @app.post('/api/vehicles/{identifier}/tracking-range')
    def local_range(identifier:str,data:LocalRange,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);require_tracking(db,v);zone=regional.settings(db,v.tenant_id)['timezone'];start=regional.local_to_utc(data.start,zone,data.start_fold,'Beginn');end=regional.local_to_utc(data.end,zone,data.end_fold,'Ende')+timedelta(seconds=59)
            if start>end:raise HTTPException(422,'Der Beginn muss vor dem Ende liegen.')
            return {'start':start.isoformat()+'Z','end':end.isoformat()+'Z'}

def require_tracking(db,v):
    if not t.active(db,v.id):raise HTTPException(409,'Tracking ist für dieses Fahrzeug nicht aktiviert.')
