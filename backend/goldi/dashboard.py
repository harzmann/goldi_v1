"""Sensor discovery metadata and personal per-vehicle dashboard preferences."""
import math,re
from sqlalchemy import select,case
from .models import SensorSeen,DashboardPreference,now
from .retention import rules,cutoff,utc
from .provider import sensor_definitions
FIELDS={'voltage_v':('Spannung','V'),'current_a':('Strom','A'),'soc_percent':('Ladezustand','%'),'input_voltage_v':('Eingang','V'),'output_voltage_v':('Ausgang','V'),'pv_power_w':('PV-Leistung','W'),'yield_today_kwh':('Tagesertrag','kWh'),'temperature_c':('Temperatur','°C'),'humidity_percent':('Luftfeuchte','%'),'value':('Messwert',''),'contact_open':('Türkontakt',''),'battery_percent':('Batterie','%'),'rotation_degrees':('Neigung','°'),'rssi_dbm':('Empfang','dBm'),'battery_mv':('Batteriespannung','mV'),'magnet':('Magnet',''),'moving':('Bewegung',''),'low_battery':('Batterie schwach','')}
def numeric(value):return type(value) in (float,int) and math.isfinite(value)
def provider_values(data):
    return {'sensor:gps:'+key:{**value,'at':data.get('at')} for key,value in (data or {}).get('metrics',{}).items()}
def direct_values(devices):
    result={}
    for device in devices:
        payload=device.get('latest') or {}
        for key,value in payload.get('metrics',{}).items():
            if not isinstance(value,dict):continue
            for field,(title,unit) in FIELDS.items():
                if field not in value:continue
                identifier=f"sensor:direct:{device['id']}:{key}.{field}"
                if len(identifier)>180:continue
                stamp=value.get('received_at') or (payload.get('measured_at') if payload.get('time_valid') else None)
                moment=utc(stamp) if isinstance(stamp,str) else stamp
                quality=value.get('quality','valid')
                requested_age=value.get('stale_after_s');max_age=max(30,min(86400,int(requested_age))) if type(requested_age) in (float,int) and math.isfinite(requested_age) else 300
                if not moment or (now()-moment).total_seconds()>max_age:quality='stale'
                result[identifier]={'value':int(value[field]) if isinstance(value[field],bool) else value[field],'quality':quality,'label':f"{value.get('name') or key} · {title}",'unit':value.get('unit','') if field=='value' else unit,'at':value.get('received_at') or (payload.get('measured_at') if payload.get('time_valid') else None)}
    return result
def observe(db,vehicle,values):
    bound=cutoff(rules(db,vehicle)['effective']['sensor_days'])
    for key,value in values.items():
        at=utc(value.get('at')) if isinstance(value.get('at'),str) else value.get('at')
        if not at or not bound<=at<=now() or not numeric(value.get('value')) or value.get('quality','valid')!='valid':continue
        if not re.fullmatch(r'sensor:(gps|direct):[A-Za-z0-9_.:-]{1,162}',key):continue
        if db.bind.dialect.name=='postgresql':from sqlalchemy.dialects.postgresql import insert
        else:from sqlalchemy.dialects.sqlite import insert
        label=str(value.get('label') or key)[:150];unit=str(value.get('unit') or '')[:20]
        stmt=insert(SensorSeen).values(vehicle_id=vehicle.id,key=key,first_seen=at,last_seen=at,label=label,unit=unit)
        db.execute(stmt.on_conflict_do_update(index_elements=['vehicle_id','key'],set_={'first_seen':case((SensorSeen.first_seen>at,at),else_=SensorSeen.first_seen),'last_seen':case((SensorSeen.last_seen<at,at),else_=SensorSeen.last_seen),'label':case((SensorSeen.last_seen<=at,label),else_=SensorSeen.label),'unit':case((SensorSeen.last_seen<=at,unit),else_=SensorSeen.unit)}))
def catalog(db,vehicle):
    bound=cutoff(rules(db,vehicle)['effective']['sensor_days']);definitions={s['key']:s for s in sensor_definitions(vehicle.mapping)}
    result=[]
    for row in db.scalars(select(SensorSeen).where(SensorSeen.vehicle_id==vehicle.id,SensorSeen.last_seen>=bound).order_by(SensorSeen.key)):
        definition=definitions.get(row.key.removeprefix('sensor:gps:')) if row.key.startswith('sensor:gps:') else None
        result.append({'id':row.key,'label':definition['label'] if definition else row.label,'unit':definition['unit'] if definition else row.unit,'last_seen':row.last_seen,'observed':True})
    known={r['id'] for r in result}
    for key,s in definitions.items():
        identifier='sensor:gps:'+key
        if identifier not in known:result.append({'id':identifier,'label':s['label'],'unit':s['unit'],'last_seen':None,'observed':False})
    return result
def configuration(db,vehicle,user):
    sensors=catalog(db,vehicle);preference=db.get(DashboardPreference,(user.id,vehicle.id))
    defaults=[s['id'] for s in sensors if s['observed']]+['map']
    if any(s['observed'] and s['id'].startswith('sensor:gps:') for s in sensors):defaults+=['history']
    if any(s['observed'] and s['id'].startswith('sensor:direct:') for s in sensors):defaults+=['energy']
    return {'widgets':preference.widgets if preference else defaults,'automatic':preference is None,'sensors':sensors}

def seed_catalog(DB):
    from .models import SchemaRevision,Vehicle,ProviderSensor
    with DB() as db:
        if db.get(SchemaRevision,'dashboard-catalog-v1'):return
        identifiers=list(db.scalars(select(Vehicle.id)))
    for identifier in identifiers:
        with DB() as db:
            vehicle=db.get(Vehicle,identifier);bound=cutoff(rules(db,vehicle)['effective']['sensor_days']);values={}
            for sample in db.scalars(select(ProviderSensor).where(ProviderSensor.vehicle_id==identifier,ProviderSensor.at>=bound).execution_options(yield_per=200)):
                for key,value in provider_values({'at':sample.at.isoformat()+'Z','metrics':sample.metrics}).items():
                    if numeric(value.get('value')) and value.get('quality','valid')=='valid' and (key not in values or value['at']>values[key]['at']):values[key]=value
            observe(db,vehicle,values);db.commit()
    with DB() as db:
        if not db.get(SchemaRevision,'dashboard-catalog-v1'):db.add(SchemaRevision(version='dashboard-catalog-v1'));db.commit()
