"""Portable settings, server-authenticated snapshots and password-encrypted exports."""
import base64,json,os,re,threading
from datetime import timedelta
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from fastapi import HTTPException
from sqlalchemy import select
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from .models import SettingsBackup,Device,Vehicle,now
from . import central_config as cc,centrals,retention

_kdf_slots=threading.BoundedSemaphore(1)
def derive(salt,password):
    if not _kdf_slots.acquire(blocking=False):raise HTTPException(429,'Dateiverarbeitung ausgelastet. Bitte erneut versuchen.')
    try:return Scrypt(salt=salt,length=32,n=32768,r=8,p=1).derive(password.encode())
    finally:_kdf_slots.release()

class Wifi(BaseModel):
    model_config=ConfigDict(extra='forbid')
    ssid:str=Field(min_length=1,max_length=32)
    password:str=Field(default='',max_length=64)
class Local(BaseModel):
    model_config=ConfigDict(extra='forbid')
    hostname:str=Field(default='goldi-local',pattern=r'^[A-Za-z0-9][A-Za-z0-9-]{0,62}$')
class Portable(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version:Literal[1]=1
    wifi:Wifi
    local:Local=Field(default_factory=Local)
    sensors:dict

def portable(value):
    try:
        value=Portable.model_validate(value).model_dump()
        sensor=cc.normalize(value['sensors'])
        allowed=set(cc.Binding.model_fields)
        data=cc.Configuration.model_validate({'version':2,'sample_interval_s':sensor.get('sample_interval_s',60),'devices':[{k:v for k,v in row.items() if k in allowed} for row in sensor['devices']]})
        value['sensors']=cc.build(data,sensor)
        # Modules are deferred; preserve only the target's existing module configuration on restore.
        value['sensors'].pop('modules',None)
        if len(json.dumps(value).encode())>24000:raise ValueError()
        return value
    except Exception:raise HTTPException(422,'Gerätesicherung hat ein ungültiges oder nicht unterstütztes Einstellungsformat.') from None

def snapshot(db,device,job,body,box):
    old=db.scalar(select(SettingsBackup).where(SettingsBackup.job_id==job.id))
    if old:return old
    value=portable(body.get('settings'));firmware=str(body.get('firmware',''))
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,30}',firmware):raise HTTPException(422,'Firmwarekennung fehlt.')
    vehicle=db.get(Vehicle,device.vehicle_id);row=SettingsBackup(device_id=device.id,tenant_id=vehicle.tenant_id,job_id=job.id,created_at=now(),firmware=firmware,sealed='');db.add(row);db.flush()
    envelope={'version':1,'id':row.id,'device_id':device.id,'tenant_id':vehicle.tenant_id,'created_at':row.created_at.isoformat()+'Z','firmware':firmware,'settings':value}
    row.sealed=box.encrypt(json.dumps(envelope).encode()).decode();db.flush()
    # Prune only after successfully creating a complete, authenticated snapshot.
    centrals.cleanup(db,now())
    return row

def envelope(row,box):
    try:value=json.loads(box.decrypt(row.sealed.encode()))
    except Exception:raise HTTPException(422,'Sicherung nicht lesbar.') from None
    if value.get('tenant_id')!=row.tenant_id or value.get('device_id')!=row.device_id:raise HTTPException(422,'Sicherungsherkunft ungültig.')
    return value

def public(row):return dict(id=row.id,device_id=row.device_id,created_at=row.created_at,firmware=row.firmware)

def export_file(row,password):
    salt=os.urandom(16);nonce=os.urandom(12)
    key=derive(salt,password)
    sealed=AESGCM(key).encrypt(nonce,row.sealed.encode(),b'goldi-settings-export-v1')
    return {'format':'goldi-settings-v1','salt':base64.b64encode(salt).decode(),'nonce':base64.b64encode(nonce).decode(),'data':base64.b64encode(sealed).decode()}

def import_file(db,user,data,password,box):
    try:
        if set(data)!={'format','salt','nonce','data'} or data['format']!='goldi-settings-v1':raise ValueError()
        salt=base64.b64decode(data['salt'],validate=True);nonce=base64.b64decode(data['nonce'],validate=True);cipher=base64.b64decode(data['data'],validate=True)
        if len(salt)!=16 or len(nonce)!=12 or len(cipher)>50000:raise ValueError()
        key=derive(salt,password)
        sealed=AESGCM(key).decrypt(nonce,cipher,b'goldi-settings-export-v1').decode()
        value=json.loads(box.decrypt(sealed.encode()));device=db.get(Device,value['device_id']);vehicle=db.get(Vehicle,device.vehicle_id) if device else None
        if not vehicle or value['tenant_id']!=vehicle.tenant_id or (user.role!='admin' and user.tenant_id!=vehicle.tenant_id):raise ValueError()
        created=retention.utc(value['created_at'])
        if not created or not retention.cutoff(365)<=created<=now()+timedelta(minutes=5):raise ValueError()
        portable(value['settings'])
    except HTTPException:raise
    except Exception:raise HTTPException(422,'Datei, Dateipasswort oder Kundenherkunft ungültig; keine Einstellungen übernommen.') from None
    old=db.get(SettingsBackup,value['id'])
    if old:
        if old.device_id!=device.id or old.tenant_id!=vehicle.tenant_id:raise HTTPException(422,'Sicherungsherkunft ungültig.')
        return old
    row=SettingsBackup(id=value['id'],device_id=device.id,tenant_id=vehicle.tenant_id,created_at=created,firmware=value['firmware'],sealed=sealed);db.add(row);db.flush();centrals.cleanup(db,now())
    return row
