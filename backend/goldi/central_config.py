"""Validated, versioned Bluetooth templates; secrets never returned by configuration reads."""
import copy,hashlib,json,re
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from fastapi import HTTPException

TEMPLATES=[
 {'id':'victron-shunt','name':'Victron SmartShunt','group':'Victron Smart','record_type':2,'key':True},
 {'id':'victron-bmv','name':'Victron BMV-712 Smart','group':'Victron Smart','record_type':2,'key':True},
 {'id':'victron-solar','name':'Victron SmartSolar MPPT','group':'Victron Smart','record_type':1,'key':True},
 {'id':'victron-orion','name':'Victron Orion-Tr Smart','group':'Victron Smart','record_type':4,'key':True},
 {'id':'teltonika-eye','name':'Teltonika EYE Sensor','group':'Teltonika EYE'},
 {'id':'shelly-ht-zb','name':'Shelly BLU H&T ZB · SBHT-203C','group':'BTHome v2','key':True,'optional_key':True},
 {'id':'shelly-door-zb','name':'Shelly BLU Door/Window ZB · SBDW-103C','group':'BTHome v2','key':True,'optional_key':True},
 {'id':'ibeacon','name':'iBeacon · Präsenz / RSSI','group':'Standard-Beacon'},
 {'id':'goldi-module','name':'goldi-Modul · Konfiguration folgt','group':'goldi','planned':True},
 {'id':'tank','name':'Frisch-/Grauwasser · Auswahl nach Tankdaten','group':'Füllstand','planned':True}]
BY_ID={t['id']:t for t in TEMPLATES}
class Binding(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(pattern=r'^[A-Za-z0-9._:-]{1,64}$')
    template:str=Field(max_length=40)
    name:str=Field(min_length=1,max_length=80)
    mac:str=Field(default='',max_length=17)
    enabled:bool=True
    stale_after_s:int=Field(default=300,ge=30,le=86400)
    key:str|None=Field(default=None,max_length=32)
    clear_key:bool=False
    uuid:str=Field(default='',max_length=36)
    major:int=Field(default=0,ge=0,le=65535)
    minor:int=Field(default=0,ge=0,le=65535)
    @model_validator(mode='after')
    def valid(self):
        t=BY_ID.get(self.template)
        if not t or t.get('planned'):raise ValueError('Diese Vorlage ist noch nicht freigegeben.')
        self.name=self.name.strip();self.mac=self.mac.upper()
        if not self.name or any(ord(c)<32 for c in self.name):raise ValueError('Bezeichnung ungültig.')
        if self.mac and not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}',self.mac):raise ValueError('MAC-Adresse ungültig.')
        if self.enabled and not self.mac and self.template!='ibeacon':raise ValueError('MAC-Adresse fehlt.')
        if self.key is not None and self.key and not re.fullmatch(r'[0-9a-fA-F]{32}',self.key):raise ValueError('Geräteschlüssel muss aus 32 Hexzeichen bestehen.')
        if self.key and not t.get('key'):raise ValueError('Diese Vorlage verwendet keinen Schlüssel.')
        if self.template=='ibeacon':
            self.uuid=self.uuid.replace('-','').lower()
            if not re.fullmatch('[0-9a-f]{32}',self.uuid):raise ValueError('iBeacon-UUID ungültig.')
        return self
class Configuration(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:Literal[2]=2
    devices:list[Binding]=Field(default_factory=list,max_length=32)
    sample_interval_s:int=Field(default=60,ge=10,le=3600,strict=True)

def load(device,box):return json.loads(box.decrypt(device.config.encode())) if device.config else {}
def stable(group,index,item):return item['mac'].lower() if item.get('mac') else hashlib.sha256(f'{group}:{index}:{item.get("uuid","")}'.encode()).hexdigest()[:20]
def normalize(config):
    if config.get('version')==2 and 'devices' in config:return copy.deepcopy(config)
    devices=[]
    for group in ('victron','eye','beacons','bthome'):
        for i,item in enumerate(config.get(group,[])):
            template=item.get('template') or ('teltonika-eye' if group=='eye' else 'ibeacon' if group=='beacons' else {1:'victron-solar',4:'victron-orion'}.get(item.get('record_type'),'victron-bmv' if 'BMV' in item.get('name','') else 'victron-shunt'))
            row={'id':item.get('id') or stable(group,i,item),'template':template,'name':item.get('name') or template,'mac':item.get('mac',''),'enabled':item.get('enabled',bool(item.get('mac') and (group!='victron' or item.get('key')))),'stale_after_s':item.get('stale_after_s',300)}
            if group=='beacons':row.update(uuid=item.get('uuid',''),major=item.get('major',0),minor=item.get('minor',0),enabled=True)
            if item.get('key'):row['key']=item['key']
            devices.append(row)
    return {'version':2,'devices':devices,'sample_interval_s':config.get('sample_interval_s',60),'modules':copy.deepcopy(config.get('modules',[]))}
def public(config):
    result=normalize(config)
    for row in result['devices']:
        row['has_key']=bool(row.pop('key',None));row.pop('clear_key',None)
    result.pop('modules',None)
    return result
def build(data,existing):
    old=normalize(existing);keys={r['id']:r for r in old['devices']};rows=[]
    if len({r.id for r in data.devices})!=len(data.devices):raise HTTPException(422,'Sensor-IDs müssen eindeutig sein.')
    enabled_macs=[]
    for binding in data.devices:
        row=binding.model_dump(exclude={'clear_key'},exclude_none=True);previous=keys.get(binding.id,{})
        if binding.key is None and not binding.clear_key and previous.get('template')==binding.template and previous.get('key'):row['key']=previous['key']
        if binding.clear_key:row.pop('key',None)
        t=BY_ID[binding.template]
        if binding.enabled and t.get('key') and not t.get('optional_key') and not row.get('key'):raise HTTPException(422,'Instant-Readout-Schlüssel fehlt.')
        if binding.enabled and binding.mac:enabled_macs.append(binding.mac)
        rows.append(row)
    if len(set(enabled_macs))!=len(enabled_macs):raise HTTPException(422,'Eine MAC-Adresse kann nicht mehrfach aktiv zugeordnet werden.')
    result={'version':2,'devices':rows,'sample_interval_s':data.sample_interval_s,'modules':old.get('modules',[])}
    if len(json.dumps(result).encode())>16000 or len(json.dumps(wire(result)).encode())>16000:raise HTTPException(413,'Konfiguration überschreitet das Gerätebudget von 16 KB.')
    return result
def wire(config,include_disabled=False):
    result=normalize(config);result.update(victron=[],eye=[],beacons=[],bthome=[])
    for row in result['devices']:
        if not row.get('enabled',True) and not include_disabled:continue
        t=BY_ID.get(row['template'],{})
        if 'record_type' in t:result['victron'].append({**row,'record_type':t['record_type']})
        elif row['template']=='teltonika-eye':result['eye'].append(row)
        elif row['template']=='ibeacon':result['beacons'].append(row)
        elif row['template'].startswith('shelly-'):result['bthome'].append(row)
    # Wire lists retain stable IDs; avoid duplicating secrets/bytes in the generic list.
    result.pop('devices',None)
    return result
