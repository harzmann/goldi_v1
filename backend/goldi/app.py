"""goldi pilot: mandatory password + TOTP, tenant-scoped API and device transport."""
import base64, hashlib, json, os, re, secrets, time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta,datetime,timezone
from pathlib import Path
from urllib.parse import urlparse
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import ec
import pyotp
from fastapi import FastAPI, Request, Response, HTTPException, Depends, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update, delete,func
from sqlalchemy.exc import IntegrityError
from .models import *
from .security import passwords, password_ok, digest, strong_password, totp_step, Limiter
from .provider import GPSProvider, ProviderError, DEFAULT_MAPPING
from .provider import sensor_definitions,location_from_row,effective_mapping
from . import sensor_management,vehicle_images,companion
from . import centrals,central_api,central_config,telemetry,telemetry_api
from . import regional
from .regional import RegionalInput,LocalRange
from typing import Annotated
from . import retention,tracking,dashboard

@dataclass
class Settings:
    database_url: str
    secret: str
    public_url: str = 'http://127.0.0.1:8097'
    gps_key: str = ''
    gps_url: str = 'https://oldtimer.fleeton.info'
    data_dir: str = '.private/runtime'
    frontend: str = 'frontend/dist'
    ota_public_key: str = ''
    production: bool = False
    preview_url: str = ''
    @classmethod
    def environment(cls):
        def val(key, default=''):
            path=os.getenv(key+'_FILE')
            return Path(path).read_text().strip() if path else os.getenv(key,default)
        return cls(val('GOLDI_DATABASE_URL','sqlite:///.private/goldi.sqlite'),val('GOLDI_SECRET'),
                   val('GOLDI_PUBLIC_URL','http://127.0.0.1:8097'),val('GPS_SERVER_KEY'),
                   val('GPS_SERVER_URL','https://oldtimer.fleeton.info'),val('GOLDI_DATA_DIR','.private/runtime'),
                   val('GOLDI_FRONTEND','frontend/dist'),val('GOLDI_OTA_PUBLIC_KEY'),val('GOLDI_ENV')=='production',val('GOLDI_PREVIEW_URL'))

class Input(BaseModel): model_config=ConfigDict(extra='forbid')
class Login(Input): email: str=Field(max_length=200); password: str=Field(max_length=200)
class PasswordChange(Input):
    current_password:str=Field(max_length=200)
    new_password:str=Field(min_length=14,max_length=200)
    code:str=Field(pattern=r'^[0-9]{6}$')
class DashboardInput(Input):
    widgets:list[Annotated[str,Field(max_length=180)]]=Field(max_length=50)
class Finish(Input):
    challenge: str=Field(max_length=100); code: str=Field(max_length=8)
    new_password: str=Field(default='',max_length=200)
class RetentionInput(Input):
    gps_cache_days: int|None=Field(default=None,ge=1,le=365,strict=True)
    teltonika_raw_days: int|None=Field(default=None,ge=1,le=365,strict=True)
    sensor_days: int|None=Field(default=None,ge=1,le=365,strict=True)
class CustomerInput(Input):
    name: str=Field(min_length=1,max_length=150)
    contact: str=Field(default='',max_length=150)
    email: str=Field(default='',max_length=200)
    phone: str=Field(default='',max_length=60)
    notes: str=Field(default='',max_length=10000)
    status: str=Field(default='pilot',pattern='^(pilot|active|inactive)$')
    retention: RetentionInput|None=None
    vehicle_limit: int|None=Field(default=None,ge=0,le=100000,strict=True)
    regional:RegionalInput|None=None
class CustomerVehicleInput(Input):
    name: str=Field(min_length=1,max_length=100)
    imei: str=Field(pattern=r'^\d{15}$')
class VehicleInput(CustomerVehicleInput):
    tenant_id: str
    source: str=Field(default='gps_reference',pattern='^(gps_reference|direct|hybrid)$')
class UserInput(Input):
    email: str=Field(min_length=3,max_length=200); tenant_id: str
class DeviceInput(Input): vehicle_id: str; name: str=Field(min_length=1,max_length=100)
class DeviceConfig(Input):
    config: dict
class SensorLabels(Input):
    labels: dict[str,Annotated[str,Field(max_length=80)]]=Field(max_length=64)
class SensorMapping(Input):
    key:str=Field(pattern=r'^[a-z][a-z0-9._-]{0,63}$')
    parameter:str=Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,63}$')
    label:str=Field(min_length=1,max_length=80)
    unit:str=Field(default='',max_length=20)
    scale:float=Field(default=1,ge=-1e9,le=1e9,allow_inf_nan=False)
    offset:float=Field(default=0,ge=-1e12,le=1e12,allow_inf_nan=False)
    invalid:list[Annotated[float,Field(allow_inf_nan=False)]]=Field(default_factory=list,max_length=16)
    own_widget:bool=True
    companion:bool=False
    energy:bool=False
    kind:str=Field(default='number',pattern='^(number|binary|status)$')
    on_label:str=Field(default='Ein',max_length=40)
    off_label:str=Field(default='Aus',max_length=40)
class SensorManagement(Input):sensors:list[SensorMapping]=Field(max_length=64)
class VehicleImageInput(Input):data_b64:str=Field(max_length=2_800_000)
class ContextScope(Input):
    marker_ids:list[Annotated[str,Field(max_length=80)]]=Field(default_factory=list,max_length=50)
    zone_ids:list[Annotated[str,Field(max_length=80)]]=Field(default_factory=list,max_length=50)
class VehicleConfiguration(SensorLabels):
    name: str=Field(min_length=1,max_length=100)
    source: str=Field(pattern='^(gps_reference|direct|hybrid)$')
    retention: RetentionInput|None=None
    mappings:list[SensorMapping]|None=Field(default=None,max_length=64)
    vin:str|None=Field(default=None,max_length=32)
class BatchInput(Input):
    event_id: str=Field(min_length=1,max_length=100)
    version: int=Field(default=1,ge=1,le=1)
    measured_at: str | None=None
    time_valid: bool=False
    uptime_ms: int=Field(ge=0)
    metrics: dict=Field(default_factory=dict)
    events: list[dict]=Field(default_factory=list,max_length=100)
    status: dict=Field(default_factory=dict)
class JobInput(Input):
    device_id: str
    kind: str=Field(pattern='^(module_command|firmware_update)$')
    payload: dict
    ttl_seconds: int=Field(default=300,ge=30,le=86400)
class JobResult(Input):
    state: str=Field(pattern='^(delivered|applied|failed|rejected)$')
    result: dict=Field(default_factory=dict)
class ReleaseInput(Input):
    version: str=Field(pattern=r'^[A-Za-z0-9._-]{1,30}$')
    target: str=Field(pattern=r'^[a-z0-9_-]{1,40}$')
    image_b64: str=Field(max_length=4000000)
    signature: str=Field(max_length=200)

def manifest_text(target,version,size,sha): return f'{target}\n{version}\n{size}\n{sha}'.encode()

def rename_mapping(existing,labels):
    mapping={key:dict(cfg) for key,cfg in effective_mapping(existing).items()}
    if any(key not in mapping for key in labels):raise HTTPException(422,'Unbekannter Sensor.')
    if any(any(ord(c)<32 or ord(c)==127 for c in label) for label in labels.values()):raise HTTPException(422,'Sensorbezeichnungen dürfen keine Steuerzeichen enthalten.')
    for key,label in labels.items():
        if label.strip():mapping[key]['label']=label.strip()
        else:mapping[key].pop('label',None)
    return {'_goldi_config':{'version':1},**mapping} if existing and '_goldi_config' in existing else mapping

def build_sensor_mapping(sensors):
    if len({s.key for s in sensors})!=len(sensors):raise HTTPException(422,'Sensor-Schlüssel müssen eindeutig sein.')
    mapping={}
    for sensor in sensors:
        if any(ord(c)<32 or ord(c)==127 for c in sensor.label+sensor.unit) or not sensor.label.strip():raise HTTPException(422,'Sensorbezeichnung oder Einheit ungültig.')
        mapping[sensor.key]=sensor.model_dump(exclude={'key'});mapping[sensor.key]['label']=sensor.label.strip()
    return mapping

def position_time(location):
    try:
        value=datetime.fromisoformat(location.get('at','').replace('Z','+00:00'))
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).timestamp()
    except (ValueError,TypeError,AttributeError):return float('-inf')

def create_app(settings=None, provider=None):
    cfg=settings or Settings.environment()
    if not cfg.secret: raise RuntimeError('GOLDI_SECRET must be provisioned; no default secret exists')
    box=Fernet(cfg.secret.encode())
    parsed=urlparse(cfg.public_url)
    if cfg.production and parsed.scheme!='https': raise RuntimeError('Production requires HTTPS')
    if not cfg.production and parsed.hostname not in ('127.0.0.1','localhost'): raise RuntimeError('Development is loopback-only')
    root=Path(cfg.data_dir); root.mkdir(parents=True,exist_ok=True)
    engine,DB=database(cfg.database_url)
    centrals.initialize(DB)
    gps=provider or GPSProvider(cfg.gps_url,cfg.gps_key)
    telematics=telemetry.Service(DB,box,cfg,gps);telematics.initialize()
    app=FastAPI(title='goldi',version='0.1.0',docs_url=None if cfg.production else '/api/docs',redoc_url=None)
    app.state.DB=DB; app.state.settings=cfg; app.state.provider=gps;app.state.telemetry=telematics
    limiter=Limiter(); dummy=passwords.hash(secrets.token_urlsafe(24))
    cookie_path='/' if cfg.preview_url else parsed.path.rstrip('/') or '/'
    def audit(db,user,action,target): db.add(Audit(actor=user.id,action=action,target=target))
    project_dir=Path(cfg.frontend)/'project'
    viewer=project_dir/'GOLDI_Zentrale_G9_Interaktiv.html'
    project_scripts=[]
    if viewer.exists():
        # HTML parsers normalize CRLF and lone CR before CSP script hashing.
        viewer_html=viewer.read_bytes().decode('utf-8').replace('\r\n','\n').replace('\r','\n')
        for script in re.findall(r'<script[^>]*>(.*?)</script>',viewer_html,re.S):
            project_scripts.append("'sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()+"'")
    @app.middleware('http')
    async def guards(request, call_next):
        route_path=request.url.path;root_path=request.scope.get('root_path','')
        if root_path and route_path.startswith(root_path+'/'):route_path=route_path[len(root_path):]
        limit=4_500_000 if route_path=='/api/admin/releases' else 2_801_000 if re.fullmatch(r'/api/vehicles/[^/]+/image',route_path) else 65536
        if route_path.startswith('/api/auth/'):limit=8192
        length=request.headers.get('content-length','0')
        if not length.isdigit() or int(length)>limit: return JSONResponse({'detail':'Request too large'},status_code=413)
        # Bound actual bytes as well: chunked transfers have no Content-Length.
        if request.method not in ('GET','HEAD','OPTIONS'):
            parts=[]; total=0
            async for chunk in request.stream():
                total+=len(chunk)
                if total>limit: return JSONResponse({'detail':'Request too large'},status_code=413)
                parts.append(chunk)
            request._body=b''.join(parts)
        origin=request.headers.get('origin')
        allowed={f'{parsed.scheme}://{parsed.netloc}'}
        if cfg.preview_url:
            preview=urlparse(cfg.preview_url)
            if preview.scheme!='https': raise RuntimeError('Preview requires HTTPS')
            allowed.add(f'{preview.scheme}://{preview.netloc}')
        if request.method not in ('GET','HEAD','OPTIONS') and origin and origin not in allowed:
            return JSONResponse({'detail':'Origin rejected'},status_code=403)
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='strict-origin'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://tile.openstreetmap.org; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        if route_path.startswith('/project/'):
            response.headers['X-Frame-Options']='SAMEORIGIN'
            response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' "+' '.join(project_scripts)+"; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; frame-src 'self'; frame-ancestors 'self'; object-src 'none'; base-uri 'self'; form-action 'self'"
        if route_path.startswith('/api/'): response.headers['Cache-Control']='no-store'
        if cfg.production: response.headers['Strict-Transport-Security']='max-age=31536000'
        return response
    def session_context(request:Request):
        with DB() as db:
            session=db.get(Session,digest(request.cookies.get('goldi_session','')))
            if not session or session.expires<now(): raise HTTPException(401,'Anmeldung mit 2FA erforderlich.')
            user=db.get(User,session.user_id)
            if not user or not user.active or not user.totp: raise HTTPException(401,'Zugang gesperrt.')
            if request.method not in ('GET','HEAD','OPTIONS') and not secrets.compare_digest(request.headers.get('x-csrf-token',''),session.csrf):
                raise HTTPException(403,'CSRF-Prüfung fehlgeschlagen.')
            return user,session
    def admin(ctx=Depends(session_context)):
        user,session=ctx
        if user.role!='admin': raise HTTPException(403,'Administration erforderlich.')
        return user,session
    def fresh_admin(ctx=Depends(admin)):
        if (now()-ctx[1].authenticated).total_seconds()>600: raise HTTPException(403,'Für diese Aktion erneut mit 2FA anmelden.')
        return ctx
    def vehicle_for(db,identifier,user):
        q=select(Vehicle).where(Vehicle.id==identifier)
        if user.role!='admin': q=q.where(Vehicle.tenant_id==user.tenant_id)
        vehicle=db.scalar(q)
        if not vehicle: raise HTTPException(404,'Fahrzeug nicht gefunden.')
        telematics.ensure(db,vehicle)
        return vehicle
    def vehicle_view(db,v):
        telematics.ensure(db,v)
        presentation=db.get(VehiclePresentation,v.id)
        connections=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id)))
        return dict(telemetry_revision=sum(c.revision for c in connections),tracking_source_id=next((c.id for c in connections if c.tracking),None),tracking_enabled=any(c.tracking for c in connections),id=v.id,name=v.name,imei=v.imei,source=v.source,provider_name=v.provider_name,tenant_id=v.tenant_id,sensors=sensor_definitions(v.mapping),retention=retention.rules(db,v),image_version=presentation.photo_version if presentation and presentation.photo else None,vin=(presentation.settings or {}).get('vin') if presentation else None,regional=regional.settings(db,v.tenant_id))
    def device_auth(request:Request):
        value=request.headers.get('authorization','')
        identifier=request.headers.get('x-goldi-device-id','')
        with DB() as db:
            device=db.get(Device,identifier)
            if not value.startswith('Bearer ') or not device or not secrets.compare_digest(device.token_hash,digest(value[7:])):
                raise HTTPException(401,'Ungültiger Gerätezugang.')
            return device
    @app.exception_handler(RequestValidationError)
    async def validation_error(request,exc):
        return JSONResponse({'detail':[{'loc':e['loc'],'msg':e['msg'],'type':e['type']} for e in exc.errors()]},status_code=422)
    @app.exception_handler(ProviderError)
    async def provider_error(request,exc): return JSONResponse({'detail':str(exc)},status_code=502)
    @app.get('/api/health')
    def health(): return {'status':'ok','version':'0.1.0'}
    @app.post('/api/auth/start')
    def login(data:Login,request:Request):
        limiter.check(('login-ip',request.client.host),30,300)
        email=data.email.strip().lower()
        limiter.check(('login',request.client.host,email))
        with DB() as db:
            db.execute(delete(Challenge).where(Challenge.expires<now()))
            user=db.scalar(select(User).where(User.email==email).with_for_update())
            if not password_ok(user.password if user else dummy,data.password) or not user or not user.active:
                raise HTTPException(401,'Zugangsdaten ungültig.')
            secret=box.decrypt(user.totp.encode()).decode() if user.totp else pyotp.random_base32()
            token=secrets.token_urlsafe(32)
            db.add(Challenge(id=digest(token),user_id=user.id,secret=box.encrypt(secret.encode()).decode(),enroll=not bool(user.totp),expires=now()+timedelta(minutes=5)))
            db.commit()
            result={'challenge':token,'stage':'verify' if user.totp else 'enroll','change_password':user.change_password}
            if not user.totp: result.update(secret=secret,uri=pyotp.TOTP(secret).provisioning_uri(user.email,issuer_name='goldi'))
            return result
    @app.post('/api/auth/finish')
    def finish(data:Finish,response:Response,request:Request):
        limiter.check(('totp',request.client.host),20,300)
        with DB() as db:
            challenge=db.get(Challenge,digest(data.challenge))
            if not challenge or challenge.used or challenge.expires<now() or challenge.attempts>=5: raise HTTPException(401,'Anmeldung abgelaufen.')
            user=db.get(User,challenge.user_id)
            if not user.active or challenge.enroll and user.totp: raise HTTPException(401,'Erneut anmelden.')
            step=totp_step(box.decrypt(challenge.secret.encode()).decode(),data.code,user.last_step)
            if step is None:
                challenge.attempts+=1; db.commit(); raise HTTPException(401,'2FA-Code ungültig oder bereits verwendet.')
            if user.change_password: strong_password(data.new_password)
            consumed=db.execute(update(Challenge).where(Challenge.id==challenge.id,Challenge.used==False,Challenge.attempts<5).values(used=True))
            changed=db.execute(update(User).where(User.id==user.id,User.last_step<step).values(last_step=step))
            if consumed.rowcount!=1 or changed.rowcount!=1: db.rollback(); raise HTTPException(401,'Code bereits verwendet.')
            if challenge.enroll: user.totp=challenge.secret
            if user.change_password:
                user.password=passwords.hash(data.new_password); user.change_password=False
            token=secrets.token_urlsafe(40); csrf=secrets.token_urlsafe(32)
            db.add(Session(id=digest(token),user_id=user.id,csrf=csrf,expires=now()+timedelta(hours=8)))
            audit(db,user,'login.2fa',user.id); db.commit()
            response.set_cookie('goldi_session',token,max_age=28800,httponly=True,secure=parsed.scheme=='https',samesite='strict',path=cookie_path)
            return {'ok':True,'csrf':csrf}
    @app.get('/api/me')
    def me(ctx=Depends(session_context)):
        user,session=ctx
        with DB() as db:region=regional.settings(db,user.tenant_id)
        return {'email':user.email,'role':user.role,'tenant_id':user.tenant_id,'csrf':session.csrf,'mfa':True,'regional':region}
    @app.post('/api/me/password')
    def change_password(data:PasswordChange,response:Response,request:Request,ctx=Depends(session_context)):
        limiter.check(('password-change',ctx[0].id),5,300)
        with DB() as db:
            user=db.scalar(select(User).where(User.id==ctx[0].id).with_for_update())
            # Recheck the session after acquiring the user lock (concurrent resets revoke it).
            if not db.get(Session,ctx[1].id) or not user or not user.active:raise HTTPException(401,'Erneut anmelden.')
            if not password_ok(user.password,data.current_password):raise HTTPException(401,'Aktuelles Passwort ungültig.')
            strong_password(data.new_password)
            if data.new_password==data.current_password:raise HTTPException(422,'Bitte ein anderes neues Passwort wählen.')
            step=totp_step(box.decrypt(user.totp.encode()).decode(),data.code,user.last_step) if user.totp else None
            if step is None:raise HTTPException(401,'2FA-Code ungültig oder bereits verwendet. Bitte den nächsten Code verwenden.')
            user.password=passwords.hash(data.new_password);user.last_step=step;user.change_password=False
            db.execute(delete(Session).where(Session.user_id==user.id));db.execute(delete(Challenge).where(Challenge.user_id==user.id))
            audit(db,user,'user.password.change',user.id);db.commit()
        response.delete_cookie('goldi_session',path=cookie_path);return {'ok':True,'reauthenticate':True}
    @app.post('/api/auth/logout')
    def logout(response:Response,ctx=Depends(session_context)):
        with DB() as db: db.execute(delete(Session).where(Session.id==ctx[1].id)); db.commit()
        response.delete_cookie('goldi_session',path=cookie_path); return {'ok':True}
    @app.get('/api/vehicles')
    def vehicles(ctx=Depends(session_context)):
        with DB() as db:
            q=select(Vehicle)
            if ctx[0].role!='admin': q=q.where(Vehicle.tenant_id==ctx[0].tenant_id)
            result=[vehicle_view(db,v) for v in db.scalars(q)];db.commit();return result
    @app.put('/api/vehicles/{identifier}/configuration')
    def configure_vehicle(identifier:str,data:VehicleConfiguration,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0])
            if ctx[0].role!='admin' and data.source!=v.source:raise HTTPException(403,'Nur die Administration darf die Datenquelle ändern.')
            name=data.name.strip()
            if not name or any(ord(c)<32 or ord(c)==127 for c in name):raise HTTPException(422,'Fahrzeugname ungültig.')
            if data.mappings is not None:
                mapping=build_sensor_mapping(data.mappings);sensor_management.invalidate_changed(db,v,effective_mapping(v.mapping),mapping);mapping={'_goldi_config':{'version':1},**mapping}
            else:mapping=rename_mapping(v.mapping,data.labels)
            v.name=name;v.source=data.source;v.mapping=mapping;telematics.sync_primary(db,v)
            if 'vin' in data.model_fields_set:
                vin=(data.vin or '').strip().upper()
                if vin and not re.fullmatch(r'[A-Z0-9-]{1,32}',vin):raise HTTPException(422,'Fahrgestell-Nr. ohne Leerzeichen/Sonderzeichen eingeben.')
                db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update());presentation=db.get(VehiclePresentation,v.id)
                if not presentation:presentation=VehiclePresentation(vehicle_id=v.id);db.add(presentation)
                presentation.settings={**(presentation.settings or {}),'vin':vin or None}
            if data.retention is not None:retention.save_rules(db,'vehicle',v.id,data.retention.model_dump())
            audit(db,ctx[0],'vehicle.configure',v.id);db.commit()
            return vehicle_view(db,v)
    @app.get('/api/vehicles/{identifier}/sensor-management')
    async def get_sensor_management(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);parameters={};error=None
            if v.source in ('gps_reference','hybrid'):
                try:parameters=(await telematics.client(telemetry.primary(db,v.id)).latest(telemetry.primary(db,v.id).imei,v.mapping)).get('parameters',{}) if telemetry.primary(db,v.id) else {}
                except ProviderError as exc:error=str(exc)
            return {'sensors':sensor_definitions(v.mapping),'parameters':[{'parameter':key,'raw':str(value)[:100]} for key,value in sorted(parameters.items()) if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',key)],'presets':sensor_management.presets(),'provider_error':error}
    @app.put('/api/vehicles/{identifier}/sensor-management')
    def manage_sensors(identifier:str,data:SensorManagement,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update())
            mapping=build_sensor_mapping(data.sensors)
            sensor_management.invalidate_changed(db,v,effective_mapping(v.mapping),mapping)
            v.mapping={'_goldi_config':{'version':1},**mapping};telematics.sync_primary(db,v);audit(db,ctx[0],'vehicle.sensors.configure',v.id);db.commit();return vehicle_view(db,v)
    @app.get('/api/vehicles/{identifier}/image')
    def get_vehicle_image(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);row=db.get(VehiclePresentation,v.id)
            if not row or not row.photo:raise HTTPException(404)
            return Response(content=row.photo,media_type='image/jpeg')
    @app.put('/api/vehicles/{identifier}/image')
    def put_vehicle_image(identifier:str,data:VehicleImageInput,ctx=Depends(session_context)):
        limiter.check(('vehicle-image',ctx[0].id),10,300)
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);photo=vehicle_images.prepare_photo(data.data_b64)
            db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update());row=db.get(VehiclePresentation,v.id)
            if not row:row=VehiclePresentation(vehicle_id=v.id);db.add(row)
            row.photo=photo;row.photo_version=uid();audit(db,ctx[0],'vehicle.image.set',v.id);db.commit();return vehicle_view(db,v)
    @app.delete('/api/vehicles/{identifier}/image')
    def delete_vehicle_image(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update());row=db.get(VehiclePresentation,v.id)
            if row:row.photo=None;row.photo_version=None
            audit(db,ctx[0],'vehicle.image.delete',v.id);db.commit();return vehicle_view(db,v)
    @app.get('/api/vehicles/{identifier}/provider-context')
    async def get_provider_context(identifier:str,ctx=Depends(admin)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);row=db.get(VehiclePresentation,v.id)
            options=await companion.context_options(gps) if v.source in ('gps_reference','hybrid') else {'markers':[],'zones':[]}
            return {**options,'scope':{k:(row.settings or {}).get(k,[]) if row else [] for k in ('marker_ids','zone_ids')}}
    @app.put('/api/vehicles/{identifier}/provider-context')
    async def put_provider_context(identifier:str,data:ContextScope,ctx=Depends(admin)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);options=await companion.context_options(gps)
            if not set(data.marker_ids)<={o['id'] for o in options['markers']} or not set(data.zone_ids)<={o['id'] for o in options['zones']}:raise HTTPException(422,'Unbekannte Orte/Zonen.')
            db.scalar(select(Vehicle).where(Vehicle.id==v.id).with_for_update());row=db.get(VehiclePresentation,v.id)
            if not row:row=VehiclePresentation(vehicle_id=v.id);db.add(row)
            row.settings={**(row.settings or {}),**data.model_dump()};audit(db,ctx[0],'vehicle.context.configure',v.id);db.commit();return {'ok':True}
    @app.get('/api/vehicles/{identifier}/sensors')
    def vehicle_sensors(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0]);return {'sensors':sensor_definitions(v.mapping)}
    @app.put('/api/vehicles/{identifier}/sensors')
    def rename_sensors(identifier:str,data:SensorLabels,ctx=Depends(session_context)):
        with DB() as db:
            v=vehicle_for(db,identifier,ctx[0])
            v.mapping=rename_mapping(v.mapping,data.labels);telematics.sync_primary(db,v);audit(db,ctx[0],'vehicle.sensor_labels',v.id);db.commit()
            return {'sensors':sensor_definitions(v.mapping)}
    @app.get('/api/customer/retention')
    def own_retention(ctx=Depends(session_context)):
        if not ctx[0].tenant_id:raise HTTPException(404)
        with DB() as db:return retention.customer_rules(db,ctx[0].tenant_id)
    @app.put('/api/customer/retention')
    def own_retention_save(data:RetentionInput,ctx=Depends(session_context)):
        if not ctx[0].tenant_id:raise HTTPException(404)
        with DB() as db:
            retention.save_rules(db,'tenant',ctx[0].tenant_id,data.model_dump());audit(db,ctx[0],'customer.retention',ctx[0].tenant_id);db.commit()
            return retention.customer_rules(db,ctx[0].tenant_id)
    @app.get('/api/admin/customers')
    def customers(ctx=Depends(admin)):
        with DB() as db:
            counts=dict(db.execute(select(Vehicle.tenant_id,func.count(Vehicle.id)).group_by(Vehicle.tenant_id)).all())
            limits={q.tenant_id:q.vehicle_limit for q in db.scalars(select(VehicleQuota))}
            return [dict(id=t.id,name=t.name,contact=t.contact,email=t.email,phone=t.phone,notes=t.notes,status=t.status,retention=retention.customer_rules(db,t.id),vehicle_limit=limits.get(t.id),vehicle_count=counts.get(t.id,0),regional=regional.settings(db,t.id)) for t in db.scalars(select(Tenant).order_by(Tenant.name))]
    @app.post('/api/admin/customers')
    def create_customer(data:CustomerInput,ctx=Depends(admin)):
        with DB() as db:
            t=Tenant(**data.model_dump(exclude={'retention','vehicle_limit','regional'})); db.add(t); db.flush()
            db.add(VehicleQuota(tenant_id=t.id,vehicle_limit=data.vehicle_limit))
            if data.regional is not None:regional.save(db,t.id,data.regional)
            if data.retention is not None:retention.save_rules(db,'tenant',t.id,data.retention.model_dump())
            audit(db,ctx[0],'customer.create',t.id); db.commit(); return {'id':t.id}
    @app.put('/api/admin/customers/{identifier}')
    def edit_customer(identifier:str,data:CustomerInput,ctx=Depends(admin)):
        with DB() as db:
            # Serialize quota edits and vehicle creation on the existing customer row.
            t=db.scalar(select(Tenant).where(Tenant.id==identifier).with_for_update())
            if not t: raise HTTPException(404)
            for k,v in data.model_dump(exclude={'retention','vehicle_limit','regional'}).items(): setattr(t,k,v)
            if 'regional' in data.model_fields_set:regional.save(db,t.id,data.regional)
            if 'vehicle_limit' in data.model_fields_set:
                quota=db.get(VehicleQuota,t.id)
                if not quota:quota=VehicleQuota(tenant_id=t.id);db.add(quota)
                quota.vehicle_limit=data.vehicle_limit
            if data.retention is not None:retention.save_rules(db,'tenant',t.id,data.retention.model_dump())
            audit(db,ctx[0],'customer.update',t.id); db.commit(); return {'ok':True}
    @app.post('/api/admin/users')
    def create_user(data:UserInput,ctx=Depends(fresh_admin)):
        with DB() as db:
            if not db.get(Tenant,data.tenant_id): raise HTTPException(404)
            email=data.email.strip().lower()
            if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):raise HTTPException(422,'E-Mail-Adresse ungültig.')
            password=secrets.token_urlsafe(20)
            u=User(email=email,password=passwords.hash(password),tenant_id=data.tenant_id,role='customer')
            db.add(u)
            try: db.flush()
            except IntegrityError: db.rollback(); raise HTTPException(409,'Benutzer existiert bereits.')
            audit(db,ctx[0],'user.create',u.id); db.commit()
            return {'id':u.id,'temporary_password':password,'enrollment_required':True,'notice':'Nur einmal sichtbar. Kein automatischer Versand.'}
    @app.get('/api/admin/users')
    def customer_users(tenant_id:str,ctx=Depends(admin)):
        with DB() as db:
            if not db.get(Tenant,tenant_id):raise HTTPException(404)
            return [dict(id=u.id,email=u.email,active=u.active,mfa=bool(u.totp)) for u in db.scalars(select(User).where(User.tenant_id==tenant_id,User.role=='customer').order_by(User.email))]
    @app.post('/api/admin/vehicles')
    def create_vehicle(data:VehicleInput,ctx=Depends(admin)):
        return insert_vehicle(data,ctx[0])
    def insert_vehicle(data,user):
        with DB() as db:
            # The customer lock covers both count and insert, including concurrent requests.
            tenant=db.scalar(select(Tenant).where(Tenant.id==data.tenant_id).with_for_update())
            if not tenant:raise HTTPException(404)
            quota=db.get(VehicleQuota,tenant.id)
            count=db.scalar(select(func.count()).select_from(Vehicle).where(Vehicle.tenant_id==tenant.id))
            if quota and quota.vehicle_limit is not None and count>=quota.vehicle_limit:
                raise HTTPException(409,f'Fahrzeuglimit erreicht: {count} von maximal {quota.vehicle_limit} Fahrzeugen. Das Kundenlimit muss zuerst erhöht werden.')
            name=data.name.strip()
            if not name or any(ord(c)<32 or ord(c)==127 for c in name):raise HTTPException(422,'Fahrzeugname ungültig.')
            v=Vehicle(**{**data.model_dump(),'name':name},mapping=DEFAULT_MAPPING); db.add(v)
            try: db.flush()
            except IntegrityError: db.rollback(); raise HTTPException(409,'IMEI bereits zugeordnet.')
            db.add(TelemetryVehicle(vehicle_id=v.id));db.add(DashboardBaseline(vehicle_id=v.id,widgets=[]));audit(db,user,'vehicle.create',v.id); db.commit(); return {'id':v.id}
    @app.get('/api/customer/vehicle-quota')
    def own_vehicle_quota(ctx=Depends(session_context)):
        user=ctx[0]
        if user.role!='customer' or not user.tenant_id:raise HTTPException(403)
        with DB() as db:
            if not db.get(Tenant,user.tenant_id):raise HTTPException(404)
            quota=db.get(VehicleQuota,user.tenant_id)
            limit=quota.vehicle_limit if quota else None
            count=db.scalar(select(func.count()).select_from(Vehicle).where(Vehicle.tenant_id==user.tenant_id))
            return {'vehicle_limit':limit,'vehicle_count':count,'remaining':None if limit is None else max(0,limit-count),'can_create':limit is None or count<limit}
    @app.post('/api/vehicles')
    def create_own_vehicle(data:CustomerVehicleInput,ctx=Depends(session_context)):
        user=ctx[0]
        if user.role!='customer' or not user.tenant_id:raise HTTPException(403)
        # Customers may create their own master data; only admins authorize provider access.
        return insert_vehicle(VehicleInput(**data.model_dump(),tenant_id=user.tenant_id,source='direct'),user)
    telemetry_api.register(app,telematics,session_context,vehicle_for,vehicle_view,audit,SensorManagement,build_sensor_mapping)
    central_api.register(app,DB,box,session_context,admin,vehicle_for,audit,cfg,limiter)
    @app.get('/api/admin/devices')
    def devices(ctx=Depends(admin)):
        return app.state.central_list(ctx=ctx)
    @app.post('/api/admin/devices')
    def create_device(data:central_api.Create,ctx=Depends(fresh_admin)):
        return app.state.central_create(data,ctx)
    @app.put('/api/admin/devices/{identifier}/config')
    def config_device(identifier:str,data:DeviceConfig,ctx=Depends(fresh_admin)):
        try:
            value=central_config.normalize(data.config)
            fields=set(central_config.Binding.model_fields)
            parsed=central_config.Configuration.model_validate({'version':2,'devices':[{k:v for k,v in row.items() if k in fields} for row in value['devices']]})
        except Exception:raise HTTPException(422,'Ungültige Sensorvorlagen-Konfiguration.') from None
        return app.state.central_configure(identifier,parsed,ctx)
    @app.post('/api/admin/devices/{identifier}/revoke')
    def revoke_device(identifier:str,ctx=Depends(fresh_admin)):
        with DB() as db:
            d=db.get(Device,identifier)
            if not d:raise HTTPException(404)
            d.token_hash=digest(secrets.token_urlsafe(64));d.status={**d.status,'access_revoked':True}
            audit(db,ctx[0],'device.revoke',d.id);db.commit();return {'ok':True}
    @app.post('/api/admin/devices/{identifier}/rotate')
    def rotate_device(identifier:str,ctx=Depends(fresh_admin)):
        with DB() as db:
            d=db.get(Device,identifier)
            if not d:raise HTTPException(404)
            token=secrets.token_urlsafe(40);d.token_hash=digest(token);d.status={**d.status,'access_revoked':False}
            audit(db,ctx[0],'device.rotate',d.id);db.commit();return {'id':d.id,'token':token,'notice':'Nur einmal sichtbar. Erneute USB-Provisionierung erforderlich.'}
    @app.post('/api/device/batches')
    def ingest(data:BatchInput,device=Depends(device_auth)):
        with DB() as db:
            payload=data.model_dump()
            if len(json.dumps(payload))>64000:raise HTTPException(413)
            try:
                result=centrals.ingest(db,db.get(Device,device.id),payload);db.commit()
            except ValueError as exc:raise HTTPException(409,str(exc))
            except IntegrityError:
                db.rollback()
                try:result=centrals.ingest(db,db.get(Device,device.id),payload);db.commit()
                except (ValueError,IntegrityError):raise HTTPException(409,'Ereignis-ID mit anderem Inhalt.')
            return {'ack':data.event_id,**result}
    @app.get('/api/device/config')
    def get_config(device=Depends(device_auth)):
        with DB() as db:
            value=app.state.central_device_config(db,db.get(Device,device.id));db.commit();return value
    @app.post('/api/device/state')
    def report_device(data:central_api.Report,device=Depends(device_auth)):
        with DB() as db:
            value=app.state.central_report(db,db.get(Device,device.id),data);db.commit();return value
    @app.post('/api/device/config-sync')
    def sync_device_config(data:central_api.ConfigSync,device=Depends(device_auth)):
        with DB() as db:
            value=app.state.central_sync_configuration(db,db.get(Device,device.id),data);db.commit();return value
    @app.get('/api/device/jobs')
    def device_jobs(device=Depends(device_auth)):
        with DB() as db:
            jobs=list(db.scalars(select(Job).where(Job.device_id==device.id,Job.state.in_(['queued','delivered','unknown'])).order_by(Job.expires,Job.id).limit(10)))
            result=[]
            for job in jobs:
                if job.expires<now():
                    if job.kind=='settings_restore' and job.state in ('delivered','unknown'):job.state='unknown'
                    else:job.state='expired';continue
                prepared=app.state.central_prepare_job(db,db.get(Device,device.id),job)
                if prepared:
                    result.append(prepared)
                    if job.state=='queued':job.state='delivered'
                else:job.state='cancelled'
            db.commit(); return result
    @app.post('/api/device/jobs/{identifier}/result')
    def job_result(identifier:str,data:JobResult,device=Depends(device_auth)):
        with DB() as db:
            job=db.get(Job,identifier)
            if not job or job.device_id!=device.id: raise HTTPException(404)
            if job.expires<now() and job.kind not in ('settings_backup','settings_restore'):raise HTTPException(409,'Auftrag abgelaufen.')
            app.state.central_job_result(db,db.get(Device,device.id),job,data);db.commit();return {'ok':True}
    @app.get('/api/admin/jobs')
    def jobs(ctx=Depends(admin)):
        with DB() as db: return [dict(id=j.id,device_id=j.device_id,kind=j.kind,state=j.state,expires=j.expires,payload=j.payload,result=j.result) for j in db.scalars(select(Job).order_by(Job.expires.desc()).limit(100))]
    @app.post('/api/admin/jobs')
    def create_job(data:JobInput,ctx=Depends(fresh_admin)):
        with DB() as db:
            device=db.get(Device,data.device_id)
            if not device:raise HTTPException(404)
            central=centrals.state_for(db,device)
            if not central or central.state=='archived':raise HTTPException(409,'Keine wartbare Zentrale.')
            if data.kind!='firmware_update' or data.payload.get('module_id'):raise HTTPException(422,'Nur Zentralen-Firmware ist freigegeben.')
            if data.kind=='firmware_update':
                release=db.get(Release,data.payload.get('release_id'))
                if not release or not release.approved or release.target!=centrals.firmware_target(centrals.state_for(db,device)):raise HTTPException(422,'Kein freigegebenes Zentralen-Release.')
            if data.kind=='module_command':
                if data.payload.get('operation') not in ('output_set','configure','read_status'): raise HTTPException(422,'Operation nicht erlaubt.')
                if not data.payload.get('module_id'): raise HTTPException(422,'Modul fehlt.')
                if data.ttl_seconds>300: raise HTTPException(422,'Modulbefehle maximal 300 Sekunden gültig.')
            j=Job(device_id=data.device_id,kind=data.kind,payload=data.payload,expires=now()+timedelta(seconds=data.ttl_seconds)); db.add(j); db.flush()
            audit(db,ctx[0],'job.create',j.id); db.commit(); return {'id':j.id}
    @app.get('/api/admin/releases')
    def releases(ctx=Depends(admin)):
        with DB() as db: return [dict(id=r.id,version=r.version,target=r.target,size=r.size,sha256=r.sha256,approved=r.approved) for r in db.scalars(select(Release))]
    @app.post('/api/admin/releases')
    def upload_release(data:ReleaseInput,ctx=Depends(fresh_admin)):
        if data.target not in centrals.FIRMWARE_LIMITS:raise HTTPException(422,'Nur Firmware der goldi-Zentrale ist freigegeben.')
        if not cfg.ota_public_key: raise HTTPException(503,'OTA-Vertrauensanker fehlt.')
        try:
            image=base64.b64decode(data.image_b64,validate=True)
            if len(image)>centrals.FIRMWARE_LIMITS[data.target] or len(image)<1000 or image[0]!=0xE9: raise ValueError()
            sha=__import__('hashlib').sha256(image).hexdigest()
            key=serialization.load_pem_public_key(cfg.ota_public_key.encode())
            key.verify(base64.b64decode(data.signature,validate=True),manifest_text(data.target,data.version,len(image),sha),ec.ECDSA(hashes.SHA256()))
        except Exception: raise HTTPException(422,'Image oder Signatur ungültig.') from None
        with DB() as db:
            identifier=uid(); target=root/'releases'; target.mkdir(exist_ok=True)
            path=target/(identifier+'.bin'); path.write_bytes(image)
            r=Release(id=identifier,version=data.version,target=data.target,sha256=sha,path=str(path),size=len(image),signature=data.signature,approved=True)
            db.add(r); audit(db,ctx[0],'release.approve',identifier); db.commit(); return {'id':identifier}
    def authorized_release(db,identifier,device):
        release=db.get(Release,identifier)
        jobs=list(db.scalars(select(Job).where(Job.device_id==device.id,Job.kind=='firmware_update',Job.state.in_(['queued','delivered']))))
        if not release or not release.approved or release.target!=centrals.firmware_target(centrals.state_for(db,device)) or not any(j.payload.get('release_id')==identifier and j.expires>now() for j in jobs): raise HTTPException(404)
        return release
    @app.get('/api/device/releases/{identifier}/manifest')
    def get_manifest(identifier:str,device=Depends(device_auth)):
        with DB() as db:
            r=authorized_release(db,identifier,device)
            return dict(id=r.id,version=r.version,target=r.target,size=r.size,sha256=r.sha256,signature=r.signature)
    @app.get('/api/device/releases/{identifier}/image')
    def get_image(identifier:str,device=Depends(device_auth)):
        with DB() as db: r=authorized_release(db,identifier,device); return FileResponse(r.path,media_type='application/octet-stream')
    @app.get('/api/admin/audit')
    def audits(ctx=Depends(admin)):
        with DB() as db: return [dict(at=a.at,actor=a.actor,action=a.action,target=a.target) for a in db.scalars(select(Audit).order_by(Audit.at.desc()).limit(100))]
    build=Path(cfg.frontend)
    if build.exists():
        if project_dir.exists(): app.mount('/project',StaticFiles(directory=project_dir,html=True),name='project')
        if (build/'assets').exists(): app.mount('/assets',StaticFiles(directory=build/'assets'),name='assets')
        @app.get('/{path:path}')
        def index(path:str):
            if path.startswith('api/'): raise HTTPException(404)
            return FileResponse(build/'index.html',headers={'Cache-Control':'no-cache'})
    return app
