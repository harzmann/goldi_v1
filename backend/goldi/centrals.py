"""Server-owned central lifecycle and immutable telemetry dispositions."""
import copy
from datetime import datetime,timedelta
from sqlalchemy import select,delete,func,update
from fastapi import HTTPException
from .models import *
from . import retention

FIRMWARE_LIMITS={'esp32s3-central':3*1024*1024,'esp32s3-mini':0x1c0000}

def firmware_target(state):
    return 'esp32s3-mini' if state and 'mini-b5-v1' in state.capabilities else 'esp32s3-central'

def lock_vehicle(db,vehicle_id):
    return db.scalar(select(Vehicle).where(Vehicle.id==vehicle_id).with_for_update())

def ensure_vehicle(db,vehicle_id):
    lock_vehicle(db,vehicle_id)
    devices=list(db.scalars(select(Device).where(Device.vehicle_id==vehicle_id)))
    # Legacy technical tracker rows never participate in the central uniqueness rule.
    legacy=[d for d in devices if not db.get(CentralState,d.id) and d.name!='Teltonika direct']
    existing=list(db.scalars(select(CentralState).where(CentralState.vehicle_id==vehicle_id)))
    single=len(legacy)+len(existing)==1
    for device in legacy:
        state=CentralState(device_id=device.id,vehicle_id=vehicle_id,state='active' if single else 'inactive',contacted_at=device.last_seen)
        db.add(state)
        # Legacy recordings remain attributable; no arbitrary winner for ambiguous fleets.
        db.add(CentralInterval(device_id=device.id,start=datetime(1970,1,1),end=None if single else now()))
    db.flush()

def initialize(DB):
    with DB() as db:
        for identifier in db.scalars(select(Vehicle.id)):ensure_vehicle(db,identifier)
        db.commit()

def state_for(db,device):
    state=db.get(CentralState,device.id)
    if not state and device.name!='Teltonika direct':
        ensure_vehicle(db,device.vehicle_id);state=db.get(CentralState,device.id)
    return state

def view(db,device):
    s=state_for(db,device)
    return dict(id=device.id,vehicle_id=device.vehicle_id,name=device.name,state=s.state if s else 'tracker',last_seen=device.last_seen,
        status={k:v for k,v in (device.status or {}).items() if k in ('firmware','queue_depth','queue_full','queue_corrupt','wifi_rssi','free_heap','access_revoked','history_records','lost_untransmitted','journal_budget_bytes','filesystem_used_bytes','filesystem_total_bytes','ble_dropped_frames','time_source','config_pending_local','sample_interval_s','storage_state','storage_medium','sd_io_errors','sd_free_bytes','ram_buffer_records','ram_buffer_bytes','ram_buffer_limit_bytes','ram_history_discarded','abandoned_pending_estimate','storage_migration','storage_migration_error','flash_state','flash_available','flash_records','flash_payload_bytes','flash_payload_limit_bytes','flash_pending','flash_lost_unconfirmed','flash_history_discarded','flash_transferred','flash_file_budget_bytes','transaction_budget_bytes','internal_guard_bytes','internal_total_bytes','internal_used_bytes','internal_reservation_denials','internal_space_busy')},
        contacted_at=s.contacted_at if s else device.last_seen,revision=s.revision if s else 0,applied_revision=s.applied_revision if s else 0,
        firmware_target=firmware_target(s),capabilities=s.capabilities if s else [],config_error=s.config_error if s else '',can_delete=bool(s and not used(db,device,s)))

def used(db,device,state):
    return bool(state.contacted_at or device.last_seen or db.scalar(select(Batch.id).where(Batch.device_id==device.id).limit(1))
        or db.scalar(select(CentralEvent.event_id).where(CentralEvent.device_id==device.id).limit(1))
        or db.scalar(select(SettingsBackup.id).where(SettingsBackup.device_id==device.id).limit(1))
        or db.scalar(select(Job.id).where(Job.device_id==device.id,Job.state.not_in(['queued','expired','cancelled'])).limit(1)))

def transition(db,device,target):
    lock_vehicle(db,device.vehicle_id);state_for(db,device);s=db.get(CentralState,device.id,populate_existing=True)
    if not s:raise HTTPException(422,'Kein goldi-Zentralengerät.')
    if target=='active' and s.state=='archived':raise HTTPException(409,'Archivierte Einheit zuerst als Reserve wiederherstellen.')
    if s.state==target:return
    if db.scalar(select(Job.id).where(Job.device_id==device.id,Job.kind=='settings_restore',Job.state.in_(['delivered','unknown'])).limit(1)):
        raise HTTPException(409,'Laufenden Restore vor einem Zustandswechsel abschließen.')
    at=now()
    if target=='active':
        for old in db.scalars(select(CentralState).where(CentralState.vehicle_id==device.vehicle_id,CentralState.state=='active')):
            old.state='inactive'
            for interval in db.scalars(select(CentralInterval).where(CentralInterval.device_id==old.device_id,CentralInterval.end==None)):interval.end=at
        db.flush()
        s.state='active';db.add(CentralInterval(device_id=device.id,start=at))
    else:
        for interval in db.scalars(select(CentralInterval).where(CentralInterval.device_id==device.id,CentralInterval.end==None)):interval.end=at
        s.state=target
    if target=='archived':
        for job in db.scalars(select(Job).where(Job.device_id==device.id,Job.state.in_(['queued','delivered']))):job.state='cancelled'
    db.flush()

def remove(db,device):
    lock_vehicle(db,device.vehicle_id);s=state_for(db,device)
    if not s or used(db,device,s):raise HTTPException(409,'Bereits verwendete Einheit bitte archivieren.')
    db.execute(delete(CentralJobRequest).where(CentralJobRequest.device_id==device.id))
    db.execute(delete(CentralConfigChange).where(CentralConfigChange.device_id==device.id))
    db.execute(delete(Job).where(Job.device_id==device.id))
    db.execute(delete(CentralInterval).where(CentralInterval.device_id==device.id))
    db.delete(s);db.flush();db.delete(device)

def ingest(db,device,payload):
    lock_vehicle(db,device.vehicle_id);s=state_for(db,device);at=now();fp=retention.fingerprint(payload)
    old=db.get(CentralEvent,(device.id,payload['event_id']))
    if old:
        if old.fingerprint!=fp:raise ValueError('Ereignis-ID mit anderem Inhalt.')
        return {'duplicate':True,'retained':bool(old.payload) if old.outcome=='unknown' else bool(db.scalar(select(Batch.id).where(Batch.device_id==device.id,Batch.event_id==old.event_id))),'outcome':old.outcome,'reason':old.reason}
    # Preserve pre-migration deduplication semantics.
    receipt=db.scalar(select(Receipt).where(Receipt.device_id==device.id,Receipt.event_id==payload['event_id']))
    if receipt:
        if receipt.fingerprint!=fp:raise ValueError('Ereignis-ID mit anderem Inhalt.')
        return {'duplicate':True,'retained':bool(db.scalar(select(Batch.id).where(Batch.device_id==device.id,Batch.event_id==payload['event_id']))),'outcome':'already_processed','reason':''}
    measured=retention.utc(payload.get('measured_at')) if payload.get('time_valid') else None
    outcome='unknown';reason='Messzeit fehlt oder ist nicht bestätigt.'
    if measured and measured>at+timedelta(minutes=5):measured=None;reason='Messzeit liegt unplausibel in der Zukunft.'
    if measured and measured<datetime(2020,1,1):measured=None;reason='Messzeit ist unplausibel.'
    policy=retention.rules(db,db.get(Vehicle,device.vehicle_id))['effective']
    if measured:
        allowed=not s or db.scalar(select(CentralInterval.id).where(CentralInterval.device_id==device.id,CentralInterval.start<=measured,
            (CentralInterval.end==None)|(CentralInterval.end>measured)).limit(1))
        if not allowed:outcome='discarded';reason='Außerhalb des Aktivierungszeitraums.'
        elif measured<retention.cutoff(policy['sensor_days']):outcome='expired';reason='Aufbewahrungsfrist abgelaufen.'
        else:outcome='accepted';reason=''
    stored=copy.deepcopy(payload)
    if outcome=='accepted':
        for key,value in list(stored.get('metrics',{}).items()):
            if not isinstance(value,dict) or 'received_at' not in value:continue
            point=retention.utc(value.get('received_at'))
            if not point or point>at+timedelta(minutes=5):
                outcome='unknown';reason='Sensor-Empfangszeit fehlt oder ist unplausibel.';break
            eligible=not s or db.scalar(select(CentralInterval.id).where(CentralInterval.device_id==device.id,CentralInterval.start<=point,(CentralInterval.end==None)|(CentralInterval.end>point)).limit(1))
            if point<retention.cutoff(policy['sensor_days']) or not eligible:stored['metrics'].pop(key,None)
    quarantined=copy.deepcopy(payload) if outcome=='unknown' else None
    db.add(CentralEvent(device_id=device.id,event_id=payload['event_id'],fingerprint=fp,received_at=at,measured_at=measured,outcome=outcome,reason=reason,payload=quarantined))
    if outcome=='accepted':retention.store_batch(db,device,stored,clock=at)
    if s:
        s.contacted_at=s.contacted_at or at
        firmware=(payload.get('status') or {}).get('firmware')
        # V2 SD can replay old firmware's immutable batches after an upgrade.
        # Its current control report, not a historical batch, owns capabilities.
        if firmware and s.capability_firmware and firmware!=s.capability_firmware and 'sd-index-v2' not in s.capabilities:s.capabilities=[c for c in s.capabilities if c=='mini-b5-v1']
    status=copy.deepcopy(payload.get('status') or {})
    if s and 'sd-index-v2' in s.capabilities:
        legacy_storage=status.get('storage_medium')!='sd' or status.get('firmware')!=s.capability_firmware
        status['firmware']=s.capability_firmware
        for key in ('storage_state','storage_medium','sd_io_errors','sd_free_bytes','ram_buffer_records','ram_buffer_bytes','ram_buffer_limit_bytes','ram_history_discarded','abandoned_pending_estimate','storage_migration','storage_migration_error','filesystem_total_bytes','filesystem_used_bytes','history_records','journal_budget_bytes','queue_depth','lost_untransmitted','flash_state','flash_available','flash_records','flash_payload_bytes','flash_payload_limit_bytes','flash_pending','flash_lost_unconfirmed','flash_history_discarded','flash_transferred','flash_file_budget_bytes','transaction_budget_bytes','internal_guard_bytes','internal_total_bytes','internal_used_bytes','internal_reservation_denials','internal_space_busy'):
            if (legacy_storage or key not in status) and key in (device.status or {}):status[key]=device.status[key]
    device.last_seen=at;device.status=status
    return {'duplicate':False,'retained':outcome in ('accepted','unknown'),'outcome':outcome,'reason':reason}

def cleanup(db,clock):
    for v in db.scalars(select(Vehicle)):
        bound=retention.cutoff(retention.rules(db,v)['effective']['sensor_days'],clock)
        ids=select(Device.id).where(Device.vehicle_id==v.id)
        db.execute(update(CentralEvent).where(CentralEvent.device_id.in_(ids),CentralEvent.outcome=='unknown',CentralEvent.received_at<bound,CentralEvent.payload!=None).values(payload=None))
    db.execute(delete(CentralEvent).where(CentralEvent.received_at<retention.cutoff(365,clock)))
    db.execute(delete(SettingsBackup).where(SettingsBackup.created_at<retention.cutoff(365,clock)))
    db.execute(delete(CentralJobRequest).where(CentralJobRequest.job_id.in_(select(Job.id).where(Job.expires<retention.cutoff(365,clock)))))
    db.execute(delete(CentralConfigChange).where(CentralConfigChange.created_at<retention.cutoff(365,clock),CentralConfigChange.state!='conflict'))
    for identifier in db.scalars(select(SettingsBackup.device_id).distinct()):
        stale=list(db.scalars(select(SettingsBackup.id).where(SettingsBackup.device_id==identifier).order_by(SettingsBackup.created_at.desc(),SettingsBackup.id.desc()).offset(5)))
        if stale:db.execute(delete(SettingsBackup).where(SettingsBackup.id.in_(stale)))
