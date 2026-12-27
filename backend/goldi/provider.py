"""GPS-Server.net user API 1.20 with bounded requests and explicit sensor mappings."""
import asyncio, json, time, ssl, math
from datetime import datetime, timedelta, timezone
import httpx
from pathlib import Path

DEFAULT_MAPPING = {
    'eye.temperature.1': {'parameter':'io10800','scale':0.01,'unit':'°C','invalid':[25000,25001,32767]},
    'eye.temperature.2': {'parameter':'io10801','scale':0.01,'unit':'°C','invalid':[25000,25001,32767]},
    'eye.humidity.1': {'parameter':'io10804','scale':1,'unit':'%','invalid':[250,251]},
    'eye.humidity.2': {'parameter':'io10805','scale':1,'unit':'%','invalid':[250,251]},
    'tracker.supply': {'parameter':'io66','scale':0.001,'unit':'V','invalid':[]},
}
DEFAULT_SENSOR_LABELS = {
    'eye.temperature.1':'Temperatur · EYE 1',
    'eye.temperature.2':'Temperatur · EYE 2',
    'eye.humidity.1':'Luftfeuchte · EYE 1',
    'eye.humidity.2':'Luftfeuchte · EYE 2',
    'tracker.supply':'Bordnetz · Tracker',
}

def effective_mapping(mapping):
    return {k:v for k,v in mapping.items() if k!='_goldi_config'} if mapping else DEFAULT_MAPPING

def mapping_signature(cfg):
    return json.dumps([cfg.get('parameter'),float(cfg.get('scale',1)),float(cfg.get('offset',0)),sorted(float(n) for n in cfg.get('invalid',[]))],separators=(',',':'))

def sensor_definitions(mapping):
    return [dict(key=key,label=cfg.get('label') or DEFAULT_SENSOR_LABELS.get(key,key),
                 custom_label=cfg.get('label',''),default_label=DEFAULT_SENSOR_LABELS.get(key,key),unit=cfg.get('unit',''),parameter=cfg['parameter'],scale=cfg.get('scale',1),offset=cfg.get('offset',0),invalid=cfg.get('invalid',[]),own_widget=cfg.get('own_widget',True),companion=cfg.get('companion',False),energy=cfg.get('energy',cfg.get('unit') in ('V','A','W','kWh','Ah')),kind=cfg.get('kind','number'),on_label=cfg.get('on_label','Ein'),off_label=cfg.get('off_label','Aus'))
            for key,cfg in effective_mapping(mapping).items()]

def location_from_row(row):
    try:
        lat,lng=float(row.get('lat')),float(row.get('lng'))
        available=math.isfinite(lat) and math.isfinite(lng) and -90<=lat<=90 and -180<=lng<=180 and (lat!=0 or lng!=0)
    except (ValueError,TypeError):lat=lng=None;available=False
    return {'lat':lat if available else None,'lng':lng if available else None,
            'available':available,'valid':available and str(row.get('loc_valid'))=='1',
            'at':row.get('dt_tracker'),'source':'gps_reference','time_basis':'tracker_record'}
def metrics(params, mapping=None):
    result={}
    for name, cfg in effective_mapping(mapping).items():
        label=cfg.get('label') or DEFAULT_SENSOR_LABELS.get(name,name)
        try:
            raw=float(params[cfg['parameter']])
            good=raw not in cfg.get('invalid',[]) and raw==raw and abs(raw)<1e10
            value=raw*cfg.get('scale',1)+cfg.get('offset',0)
            good=good and math.isfinite(value) and abs(value)<1e15 and (cfg.get('kind')!='binary' or value in (0,1))
            result[name]={'value':round(value,4) if good else None,'unit':cfg.get('unit',''),'label':label,'quality':'valid' if good else 'unavailable','mapping':mapping_signature(cfg)}
        except (KeyError,ValueError,TypeError):
            result[name]={'value':None,'unit':cfg.get('unit',''),'label':label,'quality':'unavailable','mapping':mapping_signature(cfg)}
    return result

class ProviderError(Exception): pass
class GPSProvider:
    def __init__(self, base, key, safe=False):
        if not base.startswith('https://'): raise ValueError('Provider requires HTTPS')
        self.safe=safe; self.base=base.rstrip('/'); self.key=key; self.cache={}; self.lock=asyncio.Semaphore(2)
        self.ssl_context=ssl.create_default_context()
        # The pilot provider currently sends only its leaf certificate. This public
        # Sectigo intermediate was verified up to the host's trusted root before inclusion.
        intermediate=Path(__file__).resolve().parents[1]/'certs/sectigo-dv-r36.pem'
        if intermediate.exists():self.ssl_context.load_verify_locations(cafile=str(intermediate))
    async def request(self, cmd, ttl=30):
        current=time.monotonic()
        if cmd in self.cache and self.cache[cmd][0]>current: return self.cache[cmd][1]
        if not self.key: raise ProviderError('GPS-Server.net-Zugang nicht konfiguriert.')
        async with self.lock:
            try:
                target=self.base;headers={};extensions={}
                if self.safe:
                    from .telemetry import safe_target
                    target,host,sni=await safe_target(self.base);headers={'Host':host};extensions={'sni_hostname':sni}
                async with httpx.AsyncClient(timeout=25,follow_redirects=False,verify=self.ssl_context,trust_env=False) as client:
                    async with client.stream('GET',target+'/api/api.php',params={'api':'user','key':self.key,'cmd':cmd},headers=headers,extensions=extensions) as response:
                        if response.status_code != 200: raise ProviderError('Externer Datenanbieter nicht erreichbar.')
                        raw=bytearray()
                        async for part in response.aiter_bytes():
                            raw.extend(part)
                            if len(raw)>4*1024*1024: raise ProviderError('Abfrage zu groß; Zeitraum verkleinern.')
                        try:data=json.loads(raw)
                        except ValueError:
                            if cmd.startswith('GET_ADDRESS,'):data=raw.decode('utf-8')
                            else:raise
            except ProviderError: raise
            except Exception: raise ProviderError('GPS-Abfrage fehlgeschlagen; Zugang oder Verbindung prüfen.') from None
        if not isinstance(data,(dict,list)) and not (cmd.startswith('GET_ADDRESS,') and isinstance(data,str)) or isinstance(data,dict) and ('error' in data or data.get('success') is False):
            raise ProviderError('GPS-Anbieter hat die Abfrage nicht angenommen.')
        if ttl>0 and len(raw)<=1024*1024:
            # Bound memory by bytes as well as entry count; larger histories live in the DB cache.
            for k in list(self.cache):
                if self.cache[k][0]<=current:self.cache.pop(k)
            while self.cache and (len(self.cache)>=64 or sum(v[2] for v in self.cache.values())+len(raw)>1024*1024):self.cache.pop(next(iter(self.cache)))
            self.cache[cmd]=(current+ttl,data,len(raw))
        return data
    async def latest(self, imei, mapping):
        data=await self.request('OBJECT_GET_LOCATIONS,'+imei)
        row=data.get(imei) if isinstance(data,dict) else None
        if not row: raise ProviderError('Fahrzeug im Anbieterzugang nicht vorhanden.')
        result={'source':'gps_reference','provider_name':row.get('name',''),'at':row.get('dt_tracker'),
                'received_at':row.get('dt_server'),'metrics':metrics(row.get('params',{}),mapping),
                'location':location_from_row(row),
                'speed':row.get('speed'),'parameters':row.get('params',{}),
                'details':{k:row.get(k) for k in ('plate_number','odometer','altitude','angle','dt_last_stop','dt_last_move')}}
        try:
            objects=await self.request('USER_GET_OBJECTS',300)
            candidates=objects.values() if isinstance(objects,dict) else objects
            obj=next((r for r in candidates if isinstance(r,dict) and str(r.get('imei'))==imei),None)
            if obj:
                result['details'].update({k:obj.get(k) for k in ('plate_number','vin','dt_last_stop','dt_last_move')})
                if obj.get('dt_tracker')==row.get('dt_tracker'):result['details']['odometer']=obj.get('odometer')
        except ProviderError:pass
        return result
    async def locations(self,imeis):
        identifiers=sorted(set(imeis));result={}
        for start in range(0,len(identifiers),50):
            batch=identifiers[start:start+50]
            data=await self.request('OBJECT_GET_LOCATIONS,'+';'.join(batch))
            if not isinstance(data,dict):raise ProviderError('Unbekanntes Positionsformat.')
            for imei in batch:
                row=data.get(imei)
                result[imei]=location_from_row(row) if isinstance(row,dict) else None
        return result
    async def history(self, imei, mapping, hours):
        end=datetime.now(timezone.utc).replace(second=0,microsecond=0); start=end-timedelta(hours=hours)
        data=await self.request(f'OBJECT_GET_MESSAGES,{imei},{start:%Y-%m-%d %H:%M:%S},{end:%Y-%m-%d %H:%M:%S}',60)
        if not isinstance(data,list): raise ProviderError('Unbekanntes Historienformat.')
        result=[]
        for row in data:
            if isinstance(row,list) and len(row)>=7 and isinstance(row[6],dict):
                result.append({'at':row[0],'metrics':metrics(row[6],mapping),'speed':row[5]})
        return sorted(result,key=lambda r:r['at'])
    async def messages(self,imei,start,end):
        try:
            data=await self.request(f'OBJECT_GET_MESSAGES,{imei},{start:%Y-%m-%d %H:%M:%S},{end:%Y-%m-%d %H:%M:%S}',0)
        except ProviderError as exc:
            if 'zu groß' not in str(exc) or (end-start).total_seconds()<120:raise
            middle=start+(end-start)//2
            return await self.messages(imei,start,middle)+await self.messages(imei,middle,end)
        if not isinstance(data,list):raise ProviderError('Unbekanntes Historienformat.')
        if any(not isinstance(r,list) or len(r)<7 or not isinstance(r[6],dict) for r in data):raise ProviderError('Unvollständiges Historienformat.')
        return data
