"""Customer display preferences; persisted telemetry and housekeeping stay in UTC."""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from fastapi import HTTPException
from .models import TenantRegional
COUNTRIES={
 'DE':('Deutschland','de-DE','Europe/Berlin'),'AT':('Österreich','de-AT','Europe/Vienna'),'CH':('Schweiz','de-CH','Europe/Zurich'),
 'FR':('Frankreich','fr-FR','Europe/Paris'),'NL':('Niederlande','nl-NL','Europe/Amsterdam'),'BE':('Belgien','fr-BE','Europe/Brussels'),
 'GB':('Großbritannien','en-GB','Europe/London'),'US':('USA','en-US','America/New_York'),'PL':('Polen','pl-PL','Europe/Warsaw'),
 'ES':('Spanien','es-ES','Europe/Madrid'),'IT':('Italien','it-IT','Europe/Rome')}
DEFAULT={'country':'DE','locale':'de-DE','timezone':'Europe/Berlin'}
class RegionalInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    country:Literal['DE','AT','CH','FR','NL','BE','GB','US','PL','ES','IT']='DE'
    locale:Literal['de-DE','de-AT','de-CH','fr-FR','nl-NL','fr-BE','en-GB','en-US','pl-PL','es-ES','it-IT']='de-DE'
    timezone:str=Field(default='Europe/Berlin',min_length=1,max_length=80)
    @model_validator(mode='before')
    @classmethod
    def defaults(cls,data):
        if isinstance(data,dict):
            name,locale,zone=COUNTRIES.get(data.get('country','DE'),COUNTRIES['DE'])
            return {'locale':locale,'timezone':zone,**data}
        return data
    @field_validator('timezone')
    @classmethod
    def zone(cls,value):
        value=value.strip()
        try:ZoneInfo(value)
        except (ZoneInfoNotFoundError,ValueError):raise ValueError('Unbekannte IANA-Zeitzone, z. B. Europe/Berlin.') from None
        return value
def settings(db,tenant_id):
    row=db.get(TenantRegional,tenant_id) if tenant_id else None
    return {key:getattr(row,key) for key in DEFAULT} if row else dict(DEFAULT)
def save(db,tenant_id,data):
    row=db.get(TenantRegional,tenant_id)
    if data is None:
        if row:db.delete(row)
        return
    if not row:row=TenantRegional(tenant_id=tenant_id);db.add(row)
    for key,value in data.model_dump().items():setattr(row,key,value)
class LocalRange(BaseModel):
    model_config=ConfigDict(extra='forbid')
    start:str=Field(pattern=r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$')
    end:str=Field(pattern=r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$')
    start_fold:Literal[0,1]|None=None
    end_fold:Literal[0,1]|None=None
def local_to_utc(value,zone,fold=None,label='Zeitpunkt'):
    try:local=datetime.fromisoformat(value);tz=ZoneInfo(zone)
    except (ValueError,ZoneInfoNotFoundError):raise HTTPException(422,'Ungültiges Datum oder Uhrzeit.') from None
    if local.tzinfo:raise HTTPException(422,'Eine lokale Uhrzeit ohne UTC-Offset eingeben.')
    candidates={}
    for candidate_fold in (0,1):
        try:aware=local.replace(tzinfo=tz,fold=candidate_fold);instant=aware.astimezone(timezone.utc)
        except (OverflowError,ValueError):raise HTTPException(422,'Ungültiges Datum oder Uhrzeit.') from None
        if instant.astimezone(tz).replace(tzinfo=None)==local:candidates[candidate_fold]=instant
    unique=set(candidates.values())
    if not unique:raise HTTPException(422,f'{label}: Diese Uhrzeit existiert wegen der Zeitumstellung nicht.')
    if len(unique)>1 and fold is None:raise HTTPException(422,f'{label}: Diese Uhrzeit kommt bei der Zeitumstellung zweimal vor. Erstes oder zweites Vorkommen auswählen.')
    return (candidates[fold] if len(unique)>1 else next(iter(unique))).replace(tzinfo=None)
