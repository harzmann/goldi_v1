"""Editable per-vehicle numeric mappings; presets are suggestions, never auto-enabled."""
from .provider import DEFAULT_MAPPING,DEFAULT_SENSOR_LABELS,effective_mapping,mapping_signature,metrics
from .models import TrackRecord,SensorSeen,now
from .retention import rules,cutoff
from sqlalchemy import select
SOURCE='https://wiki.teltonika-gps.com/view/FMB140_Teltonika_Data_Sending_Parameters_ID'
def presets():
    values=[]
    for i in range(4):
        values.extend([('io'+str(10800+i),f'EYE Temperatur {i+1}','°C',.01,[25000,25001,32767]),('io'+str(10804+i),f'EYE Luftfeuchte {i+1}','%',1,[250,251])])
    values += [('io66','Bordnetzspannung','V',.001,[]),('io67','Tracker-Backupbatterie','V',.001,[]),('io68','Tracker-Batteriestrom','A',.001,[]),('io16','Gesamtkilometerzähler','km',.001,[]),('io199','Streckenzähler','km',.001,[]),('io239','Zündung','0/1',1,[]),('io240','Bewegung','0/1',1,[]),('io24','GNSS-Geschwindigkeit','km/h',1,[]),('io69','GNSS-Status','Status',1,[]),('gsmlev','Mobilfunksignal','Stufe',1,[]),('gpslev','GNSS-Satelliten','Sat.',1,[]),('hdop','GNSS HDOP','',1,[]),('pdop','GNSS PDOP','',1,[]),('io84','CAN Kraftstoffmenge','l',.1,[]),('io85','CAN Motordrehzahl','U/min',1,[]),('io87','CAN Kilometerzähler','km',.001,[])]
    return [dict(parameter=p,label=l,unit=u,scale=s,offset=0,invalid=iv,source=SOURCE) for p,l,u,s,iv in values]

def cached_history(db,vehicle,samples):
    policy=rules(db,vehicle)['effective'];bound=max(cutoff(policy['gps_cache_days']),cutoff(policy['sensor_days']))
    raw={r.fingerprint:r for r in db.scalars(select(TrackRecord).where(TrackRecord.vehicle_id==vehicle.id,TrackRecord.source=='gps',TrackRecord.at>=bound,TrackRecord.fingerprint.in_([r.fingerprint for r in samples])))}
    mapping=effective_mapping(vehicle.mapping);result=[]
    for row in samples:
        record=raw.get(row.fingerprint)
        if record and len(record.payload)>=7:values=metrics(record.payload[6],vehicle.mapping)
        else:
            values={}
            for key,cfg in mapping.items():
                value=row.metrics.get(key)
                if not value:continue
                signature=value.get('mapping')
                if signature is None and key in DEFAULT_MAPPING:signature=mapping_signature(DEFAULT_MAPPING[key])
                if signature==mapping_signature(cfg):values[key]={**value,'label':cfg.get('label') or DEFAULT_SENSOR_LABELS.get(key,key),'unit':cfg.get('unit','')}
        result.append({'at':row.at.isoformat()+'Z','metrics':values})
    return result

def invalidate_changed(db,vehicle,previous,current):
    changed={key for key,cfg in previous.items() if key not in current or mapping_signature(cfg)!=mapping_signature(current[key])}
    for key in changed:
        row=db.get(SensorSeen,(vehicle.id,'sensor:gps:'+key))
        if row:db.delete(row)
