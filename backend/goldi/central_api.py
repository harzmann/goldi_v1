"""Tenant-scoped central management; device-only settings transport."""
import json,secrets
from datetime import timedelta
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,delete,func
from fastapi import Depends,HTTPException,Query
from .models import *
from .security import digest
from . import centrals as core,central_config as cc,central_backups as backups,retention

class Input(BaseModel):model_config=ConfigDict(extra='forbid')
class Create(Input):
    vehicle_id:str
    name:str=Field(min_length=1,max_length=100)
    acknowledge_additional:bool=False
class State(Input):state:Literal['active','inactive','archived']
class Report(Input):
    firmware:str=Field(max_length=30)
    capabilities:list[str]=Field(default_factory=list,max_length=16)
    applied_revision:int=Field(default=0,ge=0)
    config_error:str=Field(default='',max_length=200)
    config_pending_local:bool=False
    sample_interval_s:int=Field(default=60,ge=10,le=3600)
class ConfigSync(Input):
    change_id:str=Field(pattern=r'^[A-Za-z0-9._:-]{1,80}$')
    base_revision:int=Field(ge=0)
    config:cc.Configuration
class ConfigResolution(Input):
    change_id:str=Field(pattern=r'^[A-Za-z0-9._:-]{1,80}$')
    expected_revision:int=Field(ge=0)
    choice:Literal['local','portal']
class PortalConfiguration(cc.Configuration):
    expected_revision:int|None=Field(default=None,ge=0)
class Maintenance(Input):
    kind:Literal['firmware_update','settings_backup','settings_restore']
    request_id:str=Field(pattern=r'^[A-Za-z0-9._:-]{1,80}$')
    release_id:str|None=None
    backup_id:str|None=None
class FilePassword(Input):password:str=Field(min_length=12,max_length=200)
class Import(FilePassword):file:dict

def pending_restore(db,device_id):
    return db.scalar(select(Job).where(Job.device_id==device_id,Job.kind=='settings_restore',Job.state.in_(['queued','delivered','unknown'])).limit(1))

def register(app,DB,box,session_context,admin,vehicle_for,audit,cfg,limiter):
    def fresh(ctx=Depends(session_context)):
        if (now()-ctx[1].authenticated).total_seconds()>600:raise HTTPException(403,'Für diese Aktion erneut mit 2FA anmelden.')
        return ctx
    def device_for(db,identifier,user):
        device=db.get(Device,identifier)
        if not device:raise HTTPException(404,'Zentrale nicht gefunden.')
        vehicle_for(db,device.vehicle_id,user)
        if not core.state_for(db,device):raise HTTPException(404,'Keine goldi-Zentrale.')
        return device
    def writable(db,device):
        if core.state_for(db,device).state=='archived':raise HTTPException(409,'Einheit ist archiviert.')
    def desired(device,state):return json.loads(box.decrypt(state.desired_config.encode())) if state.desired_config else cc.load(device,box)
    def seal(value):return box.encrypt(json.dumps(value).encode()).decode()
    def unseal(value):return json.loads(box.decrypt(value.encode()))
    def conflict_for(db,device):
        return db.scalar(select(CentralConfigChange).where(CentralConfigChange.device_id==device.id,CentralConfigChange.state=='conflict').order_by(CentralConfigChange.created_at.desc()).limit(1))
    def differences(local,portal):
        a={r['id']:r for r in cc.normalize(local)['devices']};b={r['id']:r for r in cc.normalize(portal)['devices']};result=[]
        for identifier in sorted(a.keys()|b.keys()):
            fields=['added'] if identifier not in b else ['removed'] if identifier not in a else [k for k in ('template','name','mac','enabled','stale_after_s','key','uuid','major','minor') if a[identifier].get(k)!=b[identifier].get(k)]
            if fields:result.append({'id':identifier,'name':(a.get(identifier) or b[identifier]).get('name',identifier),'fields':fields})
        return result
    def sync_reply(row):
        if row.state=='conflict':return {'state':'conflict','change_id':row.change_id}
        if row.state!='applied':raise HTTPException(409,'Lokale Änderung wurde durch einen neueren Stand abgelöst.')
        return {'state':'applied','change_id':row.change_id,'revision':row.result_revision,'config':cc.wire(unseal(row.sealed_result),include_disabled=True)}
    def job_view(job):
        return {'id':job.id,'device_id':job.device_id,'kind':job.kind,'state':job.state,'expires':job.expires,'result':job.result,
            'release_id':job.payload.get('release_id'),'backup_id':job.payload.get('backup_id')}
    @app.get('/api/central-templates')
    def templates(ctx=Depends(session_context)):return {'templates':cc.TEMPLATES,'maximum_devices':32,'maximum_config_bytes':16000}
    @app.get('/api/centrals')
    def list_centrals(vehicle_id:str|None=None,ctx=Depends(session_context)):
        with DB() as db:
            q=select(Vehicle)
            if ctx[0].role!='admin':q=q.where(Vehicle.tenant_id==ctx[0].tenant_id)
            if vehicle_id:q=q.where(Vehicle.id==vehicle_id)
            result=[]
            for vehicle in db.scalars(q):
                core.ensure_vehicle(db,vehicle.id)
                result.extend(core.view(db,d) for d in db.scalars(select(Device).join(CentralState,CentralState.device_id==Device.id).where(Device.vehicle_id==vehicle.id).order_by(CentralState.created_at)))
            db.commit();return result
    @app.post('/api/centrals')
    def create(data:Create,ctx=Depends(fresh)):
        with DB() as db:
            v=vehicle_for(db,data.vehicle_id,ctx[0]);core.ensure_vehicle(db,v.id)
            count=db.scalar(select(func.count()).select_from(CentralState).where(CentralState.vehicle_id==v.id))
            if count and not data.acknowledge_additional:raise HTTPException(409,'Für dieses Fahrzeug besteht bereits eine Einheit. Weitere Einheit ausdrücklich als inaktive Reserve anlegen.')
            token=secrets.token_urlsafe(40);device=Device(vehicle_id=v.id,name=data.name.strip(),token_hash=digest(token));db.add(device);db.flush()
            state=CentralState(device_id=device.id,vehicle_id=v.id,state='inactive' if count else 'active');db.add(state)
            if not count:db.add(CentralInterval(device_id=device.id,start=now()))
            db.flush();audit(db,ctx[0],'central.create',device.id);result=core.view(db,device);db.commit()
            return {**result,'token':token,'notice':'Gerätezugang nur einmal sichtbar. Über autorisierte USB-Provisionierung einrichten.'}
    @app.put('/api/centrals/{identifier}/state')
    def transition(identifier:str,data:State,ctx=Depends(fresh)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);core.transition(db,device,data.state);audit(db,ctx[0],'central.'+data.state,device.id);result=core.view(db,device);db.commit();return result
    @app.delete('/api/centrals/{identifier}')
    def remove(identifier:str,ctx=Depends(fresh)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);core.remove(db,device);audit(db,ctx[0],'central.delete',identifier);db.commit();return {'ok':True}
    @app.get('/api/centrals/{identifier}/configuration')
    def get_configuration(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);state=core.state_for(db,device);value=cc.public(desired(device,state));conflict=conflict_for(db,device)
            result={**value,**core.view(db,device),'pending_restore':bool(pending_restore(db,device.id)),'local_conflict':{'change_id':conflict.change_id,'base_revision':conflict.base_revision,'configuration':cc.public(unseal(conflict.sealed)),'differences':differences(unseal(conflict.sealed),desired(device,state))} if conflict else None};db.commit();return result
    @app.put('/api/centrals/{identifier}/configuration')
    def configure(identifier:str,data:PortalConfiguration,ctx=Depends(fresh)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);core.lock_vehicle(db,device.vehicle_id);state=core.state_for(db,device);db.refresh(state);writable(db,device)
            if pending_restore(db,device.id):raise HTTPException(409,'Restore ist noch nicht abgeschlossen.')
            state=core.state_for(db,device)
            expected=getattr(data,'expected_revision',None)
            if expected is not None and expected!=state.revision:raise HTTPException(409,'Konfiguration wurde geändert. Bitte neu laden.')
            value=cc.build(data,desired(device,state));state.desired_config=box.encrypt(json.dumps(value).encode()).decode();state.revision+=1;state.config_error=''
            audit(db,ctx[0],'central.configure',identifier);db.commit();return {'revision':state.revision,'applied_revision':state.applied_revision,'notice':'Gespeichert; Übernahme durch Zentrale ausstehend.'}
    @app.post('/api/centrals/{identifier}/configuration/resolve')
    def resolve_configuration(identifier:str,data:ConfigResolution,ctx=Depends(fresh)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);core.lock_vehicle(db,device.vehicle_id);state=core.state_for(db,device);db.refresh(state);writable(db,device)
            if pending_restore(db,device.id):raise HTTPException(409,'Restore zuerst abschließen.')
            row=conflict_for(db,device)
            if not row or row.change_id!=data.change_id or state.revision!=data.expected_revision:raise HTTPException(409,'Konfliktstand wurde geändert. Bitte neu laden.')
            value=unseal(row.sealed) if data.choice=='local' else desired(device,state)
            state.revision+=1;state.desired_config=seal(value);row.result_revision=state.revision;row.sealed_result=seal(value);row.state='applied';state.config_error=''
            audit(db,ctx[0],'central.config.resolve.'+data.choice,device.id);db.commit();return {'revision':state.revision,'notice':'Konflikt aufgelöst; Gerätebestätigung ausstehend.'}
    @app.get('/api/centrals/{identifier}/unresolved')
    def unresolved(identifier:str,ctx=Depends(session_context)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);bound=retention.cutoff(retention.rules(db,db.get(Vehicle,device.vehicle_id))['effective']['sensor_days'])
            rows=list(db.scalars(select(CentralEvent).where(CentralEvent.device_id==device.id,CentralEvent.outcome=='unknown',CentralEvent.received_at>=bound).order_by(CentralEvent.received_at.desc()).limit(100)))
            return [dict(event_id=r.event_id,received_at=r.received_at,reason=r.reason,payload=r.payload) for r in rows if r.payload]
    @app.get('/api/central-jobs')
    def jobs(ctx=Depends(session_context)):
        with DB() as db:
            q=select(Job).join(Device).join(Vehicle)
            if ctx[0].role!='admin':q=q.where(Vehicle.tenant_id==ctx[0].tenant_id)
            return [job_view(j) for j in db.scalars(q.order_by(Job.expires.desc()).limit(100))]
    @app.get('/api/central-releases')
    def releases(ctx=Depends(session_context)):
        with DB() as db:return [dict(id=r.id,version=r.version,target=r.target,size=r.size) for r in db.scalars(select(Release).where(Release.approved==True,Release.target.in_(core.FIRMWARE_LIMITS)))]
    @app.get('/api/central-backups')
    def backup_list(ctx=Depends(session_context)):
        with DB() as db:
            q=select(SettingsBackup).where(SettingsBackup.created_at>=retention.cutoff(365))
            if ctx[0].role!='admin':q=q.where(SettingsBackup.tenant_id==ctx[0].tenant_id)
            return [backups.public(r) for r in db.scalars(q.order_by(SettingsBackup.created_at.desc()))]
    @app.post('/api/central-backups/{identifier}/export')
    def export(identifier:str,data:FilePassword,ctx=Depends(fresh)):
        limiter.check(('settings-file',ctx[0].id),4,60)
        with DB() as db:
            row=db.get(SettingsBackup,identifier)
            if not row or row.created_at<retention.cutoff(365):raise HTTPException(404)
            device_for(db,row.device_id,ctx[0]);audit(db,ctx[0],'settings.export',identifier);value=backups.export_file(row,data.password);db.commit();return value
    @app.post('/api/central-backups/import')
    def import_backup(data:Import,ctx=Depends(fresh)):
        limiter.check(('settings-file',ctx[0].id),4,60)
        with DB() as db:
            row=backups.import_file(db,ctx[0],data.file,data.password,box);audit(db,ctx[0],'settings.import',row.id);value=backups.public(row);db.commit();return value
    @app.post('/api/centrals/{identifier}/maintenance')
    def maintain(identifier:str,data:Maintenance,ctx=Depends(fresh)):
        with DB() as db:
            device=device_for(db,identifier,ctx[0]);core.lock_vehicle(db,device.vehicle_id);writable(db,device);state=core.state_for(db,device)
            fp=retention.fingerprint(data.model_dump())
            previous=db.get(CentralJobRequest,(device.id,data.request_id))
            if previous:
                if previous.fingerprint!=fp:raise HTTPException(409,'Auftrags-ID mit anderem Inhalt.')
                return job_view(db.get(Job,previous.job_id))
            if pending_restore(db,device.id):raise HTTPException(409,'Vorherigen Restore zuerst abschließen.')
            if db.scalar(select(func.count()).select_from(Job).where(Job.device_id==device.id,Job.state.in_(['queued','delivered','unknown'])))>=4:raise HTTPException(409,'Zuerst offene Wartungsaufträge abschließen.')
            payload={}
            if data.kind=='firmware_update':
                release=db.get(Release,data.release_id)
                if not release or not release.approved or release.target!=core.firmware_target(state):raise HTTPException(422,'Kein freigegebenes Zentralen-Release.')
                payload={'release_id':release.id}
            else:
                if 'settings-backup-v1' not in state.capabilities:raise HTTPException(409,'Zentralen-Firmware unterstützt Backup/Restore noch nicht. Zuerst aktualisieren.')
                if data.kind=='settings_restore':
                    row=db.get(SettingsBackup,data.backup_id);vehicle=db.get(Vehicle,device.vehicle_id)
                    if not row or row.tenant_id!=vehicle.tenant_id or row.created_at<retention.cutoff(365):raise HTTPException(404,'Eigene gültige Sicherung nicht gefunden.')
                    value=backups.envelope(row,box);value['settings']['sensors']['modules']=cc.normalize(desired(device,state)).get('modules',[])
                    state.revision+=1
                    payload={'backup_id':row.id,'revision':state.revision,'sealed_settings':box.encrypt(json.dumps(value['settings']).encode()).decode()}
            job=Job(device_id=device.id,kind=data.kind,payload=payload,expires=now()+timedelta(days=1));db.add(job);db.flush()
            db.add(CentralJobRequest(device_id=device.id,request_id=data.request_id,job_id=job.id,fingerprint=fp));audit(db,ctx[0],data.kind+'.request',job.id);result=job_view(job);db.commit();return result

    # Callbacks used by the existing authenticated device transport.
    def configuration(db,device):
        state=core.state_for(db,device)
        if state:
            state.contacted_at=state.contacted_at or now();device.last_seen=now()
            if state.state=='archived':return {'device_id':device.id,'config':None,'state':'archived','revision':state.revision}
            if pending_restore(db,device.id):return {'device_id':device.id,'config':None,'pending_restore':True,'revision':state.revision}
            if state.desired_config and 'config-v2' not in state.capabilities:
                return {'device_id':device.id,'config':None,'revision':0,'upgrade_required':True,'state':state.state}
            value=desired(device,state)
            value=cc.wire(value,include_disabled='config-sync-v1' in state.capabilities) if 'config-v2' in state.capabilities else value
            if value.get('bthome') and 'bthome-v2' not in state.capabilities:
                state.config_error='Zentralen-Firmware benötigt BTHome-v2-Unterstützung.'
                return {'device_id':device.id,'config':None,'revision':state.revision,'upgrade_required':True,'state':state.state}
            return {'device_id':device.id,'config':value,'revision':state.revision,'state':state.state,'server_time':now().isoformat()+'Z'}
        return {'device_id':device.id,'config':cc.load(device,box),'revision':0}
    def report(db,device,data):
        state=core.state_for(db,device)
        if not state:raise HTTPException(404)
        state.contacted_at=state.contacted_at or now();device.last_seen=now()
        state.capability_firmware=data.firmware
        state.capabilities=[c for c in data.capabilities if c in ('config-v2','bthome-v2','settings-backup-v1','config-sync-v1','ring-history-v1','mini-b5-v1','sd-index-v2','flash-fallback-v1')]
        device.status={**(device.status or {}),'firmware':data.firmware,'config_pending_local':data.config_pending_local,'sample_interval_s':data.sample_interval_s}
        if data.applied_revision>state.revision:raise HTTPException(422,'Unbekannte Konfigurationsrevision.')
        if not data.config_pending_local and data.applied_revision>=state.applied_revision and not pending_restore(db,device.id):
            state.applied_revision=data.applied_revision;state.config_error=data.config_error
            if data.applied_revision==state.revision and state.desired_config and not data.config_error:device.config=state.desired_config
        return {'ok':True,'state':state.state,'revision':state.revision}
    def sync_configuration(db,device,data):
        core.lock_vehicle(db,device.vehicle_id);state=core.state_for(db,device)
        if not state or state.state=='archived':raise HTTPException(409,'Keine beschreibbare Zentrale.')
        state.contacted_at=state.contacted_at or now();device.last_seen=now()
        if pending_restore(db,device.id):raise HTTPException(409,'Restore zuerst abschließen.')
        fp=retention.fingerprint(data.model_dump());old=db.get(CentralConfigChange,(device.id,data.change_id))
        if old:
            if old.fingerprint!=fp:raise HTTPException(409,'Änderungs-ID mit anderem Inhalt.')
            return sync_reply(old)
        if data.base_revision>state.revision:raise HTTPException(422,'Unbekannte Ausgangsrevision.')
        value=cc.build(data.config,desired(device,state))
        for previous in db.scalars(select(CentralConfigChange).where(CentralConfigChange.device_id==device.id,CentralConfigChange.state=='conflict')):previous.state='superseded'
        row=CentralConfigChange(device_id=device.id,change_id=data.change_id,base_revision=data.base_revision,fingerprint=fp,sealed=seal(value));db.add(row)
        # A stale base always needs an explicit choice; do not infer freshness from clocks.
        if data.base_revision==state.revision:
            state.revision+=1;state.desired_config=seal(value);row.state='applied';row.result_revision=state.revision;row.sealed_result=seal(value);state.config_error=''
        else:row.state='conflict';state.config_error='Lokale und Portaländerungen benötigen eine Entscheidung.'
        db.flush();return sync_reply(row)
    def prepare_job(db,device,job):
        state=core.state_for(db,device)
        if not state or state.state=='archived' or job.kind not in ('firmware_update','settings_backup','settings_restore'):return None
        if job.kind=='firmware_update':
            release=db.get(Release,job.payload.get('release_id'))
            if not release or release.target!=core.firmware_target(state) or job.payload.get('module_id'):return None
        payload={k:v for k,v in job.payload.items() if k!='sealed_settings'}
        if job.kind=='settings_restore':
            settings=json.loads(box.decrypt(job.payload['sealed_settings'].encode()));settings['sensors']=cc.wire(settings['sensors']);payload['settings']=settings
        return dict(id=job.id,kind=job.kind,payload=payload,expires=job.expires.isoformat()+'Z')
    def result(db,device,job,data):
        state=core.state_for(db,device)
        if job.state in ('applied','failed','rejected','cancelled'):
            if job.state!=data.state:raise HTTPException(409,'Auftrag ist bereits abgeschlossen.')
            return
        sanitized={k:data.result[k] for k in ('firmware','boot_version','detail','revision') if k in data.result}
        if job.kind=='settings_backup' and data.state=='applied':
            row=backups.snapshot(db,device,job,data.result,box);sanitized={'backup_id':row.id,'firmware':row.firmware}
        if job.kind=='firmware_update' and data.state=='applied':
            release=db.get(Release,job.payload.get('release_id'))
            if not release or data.result.get('boot_version')!=release.version:
                job.state='failed';job.result={'detail':'Gemeldete Boot-Version entspricht nicht dem beauftragten Release.'};return
        if job.kind=='settings_restore' and data.state in ('applied','failed','rejected'):
            if data.state=='applied':
                if data.result.get('revision')!=job.payload['revision']:raise HTTPException(409,'Restore-Revision stimmt nicht überein.')
                portable=json.loads(box.decrypt(job.payload['sealed_settings'].encode()));state.desired_config=box.encrypt(json.dumps(portable['sensors']).encode()).decode()
                device.config=state.desired_config;state.applied_revision=job.payload['revision'];state.config_error=''
            else:state.revision+=1;state.config_error='Restore fehlgeschlagen; bisherige Einstellungen beibehalten.'
        job.state=data.state;job.result=sanitized
        if data.state in ('applied','failed','rejected') and job.kind=='settings_restore':job.payload={k:v for k,v in job.payload.items() if k!='sealed_settings'}
    app.state.central_device_config=configuration;app.state.central_report=report;app.state.central_prepare_job=prepare_job;app.state.central_job_result=result;app.state.central_sync_configuration=sync_configuration
    app.state.central_create=create;app.state.central_list=list_centrals;app.state.central_configure=configure
