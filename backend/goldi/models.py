from datetime import datetime, timezone
import uuid
from sqlalchemy import create_engine, String, Text, DateTime, Boolean, Integer, ForeignKey, JSON, UniqueConstraint,Float,LargeBinary,CheckConstraint,Index,func,select,update,insert
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.schema import CreateIndex

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
def uid(): return str(uuid.uuid4())
class Base(DeclarativeBase): pass
class Tenant(Base):
    __tablename__ = 'tenants'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(150))
    contact: Mapped[str] = mapped_column(String(150), default='')
    email: Mapped[str] = mapped_column(String(200), default='')
    phone: Mapped[str] = mapped_column(String(60), default='')
    notes: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(30), default='pilot')
class User(Base):
    __tablename__ = 'users'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20), default='customer')
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey('tenants.id'), nullable=True)
    totp: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_step: Mapped[int] = mapped_column(Integer, default=0)
    change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
class Challenge(Base):
    __tablename__ = 'challenges'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    secret: Mapped[str] = mapped_column(Text)
    enroll: Mapped[bool] = mapped_column(Boolean)
    expires: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
class Session(Base):
    __tablename__ = 'sessions'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    csrf: Mapped[str] = mapped_column(String(64))
    expires: Mapped[datetime] = mapped_column(DateTime)
    authenticated: Mapped[datetime] = mapped_column(DateTime, default=now)
class Vehicle(Base):
    __tablename__ = 'vehicles'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey('tenants.id'))
    name: Mapped[str] = mapped_column(String(100))
    imei: Mapped[str] = mapped_column(String(20), unique=True)
    source: Mapped[str] = mapped_column(String(30), default='gps_reference')
    provider_name: Mapped[str] = mapped_column(String(100), default='')
    mapping: Mapped[dict] = mapped_column(JSON, default=dict)
class Device(Base):
    __tablename__ = 'devices'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    vehicle_id: Mapped[str] = mapped_column(ForeignKey('vehicles.id'))
    name: Mapped[str] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(String(64))
    config: Mapped[str] = mapped_column(Text, default='')
    last_seen: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[dict] = mapped_column(JSON, default=dict)
class Batch(Base):
    __tablename__ = 'batches'
    __table_args__ = (UniqueConstraint('device_id','event_id'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    device_id: Mapped[str] = mapped_column(ForeignKey('devices.id'))
    event_id: Mapped[str] = mapped_column(String(100))
    received_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    payload: Mapped[dict] = mapped_column(JSON)
class Release(Base):
    __tablename__ = 'releases'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    version: Mapped[str] = mapped_column(String(30))
    target: Mapped[str] = mapped_column(String(40))
    sha256: Mapped[str] = mapped_column(String(64))
    path: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    signature: Mapped[str] = mapped_column(Text)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
class Job(Base):
    __tablename__ = 'jobs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    device_id: Mapped[str] = mapped_column(ForeignKey('devices.id'))
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(20), default='queued')
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    expires: Mapped[datetime] = mapped_column(DateTime)
class Audit(Base):
    __tablename__ = 'audit'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(100))
    target: Mapped[str] = mapped_column(String(100))

class RetentionPolicy(Base):
    __tablename__='retention_policies'
    __table_args__=(CheckConstraint('(tenant_id IS NULL) <> (vehicle_id IS NULL)'),)
    id: Mapped[str]=mapped_column(String(80),primary_key=True)
    tenant_id: Mapped[str|None]=mapped_column(ForeignKey('tenants.id'),nullable=True,unique=True)
    vehicle_id: Mapped[str|None]=mapped_column(ForeignKey('vehicles.id'),nullable=True,unique=True)
    gps_cache_days: Mapped[int|None]=mapped_column(Integer,nullable=True)
    teltonika_raw_days: Mapped[int|None]=mapped_column(Integer,nullable=True)
    sensor_days: Mapped[int|None]=mapped_column(Integer,nullable=True)

class TrackRecord(Base):
    __tablename__='track_records'
    __table_args__=(UniqueConstraint('vehicle_id','source','fingerprint'),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    source: Mapped[str]=mapped_column(String(20))
    fingerprint: Mapped[str]=mapped_column(String(64))
    at: Mapped[datetime]=mapped_column(DateTime,index=True)
    lat: Mapped[float|None]=mapped_column(Float,nullable=True)
    lng: Mapped[float|None]=mapped_column(Float,nullable=True)
    speed: Mapped[float|None]=mapped_column(Float,nullable=True)
    gps_valid: Mapped[bool|None]=mapped_column(Boolean,nullable=True)
    # Full provider messages are retained only for the GPS-cache window.
    payload: Mapped[list]=mapped_column(JSON,default=list)

class ProviderSensor(Base):
    __tablename__='provider_sensors'
    __table_args__=(UniqueConstraint('vehicle_id','fingerprint'),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    fingerprint: Mapped[str]=mapped_column(String(64))
    at: Mapped[datetime]=mapped_column(DateTime,index=True)
    metrics: Mapped[dict]=mapped_column(JSON)

class CacheDay(Base):
    __tablename__='gps_cache_days'
    __table_args__=(UniqueConstraint('vehicle_id','day'),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    day: Mapped[datetime]=mapped_column(DateTime,index=True)
    synced_at: Mapped[datetime]=mapped_column(DateTime,default=now)
    row_count: Mapped[int]=mapped_column(Integer,default=0)

class BatchClock(Base):
    __tablename__='batch_clocks'
    batch_id: Mapped[str]=mapped_column(ForeignKey('batches.id',ondelete='CASCADE'),primary_key=True)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    at: Mapped[datetime]=mapped_column(DateTime,index=True)
    kind: Mapped[str]=mapped_column(String(20))

class Receipt(Base):
    __tablename__='telemetry_receipts'
    __table_args__=(UniqueConstraint('device_id','event_id'),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    device_id: Mapped[str]=mapped_column(ForeignKey('devices.id'),index=True)
    event_id: Mapped[str]=mapped_column(String(100))
    fingerprint: Mapped[str]=mapped_column(String(64))
    at: Mapped[datetime]=mapped_column(DateTime,index=True)

class RawPacket(Base):
    __tablename__='teltonika_raw_packets'
    __table_args__=(UniqueConstraint('vehicle_id','fingerprint'),)
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    at: Mapped[datetime]=mapped_column(DateTime,index=True)
    fingerprint: Mapped[str]=mapped_column(String(64))
    wire: Mapped[bytes]=mapped_column(LargeBinary)

class MaintenanceRun(Base):
    __tablename__='maintenance_runs'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    kind: Mapped[str]=mapped_column(String(30))
    started_at: Mapped[datetime]=mapped_column(DateTime,default=now,index=True)
    finished_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    result: Mapped[dict]=mapped_column(JSON,default=dict)
    ok: Mapped[bool]=mapped_column(Boolean,default=False)

class SchemaRevision(Base):
    __tablename__='goldi_schema_revisions'
    version: Mapped[str]=mapped_column(String(80),primary_key=True)
    applied_at: Mapped[datetime]=mapped_column(DateTime,default=now)

class VehicleQuota(Base):
    __tablename__='customer_vehicle_quotas'
    __table_args__=(CheckConstraint('vehicle_limit IS NULL OR vehicle_limit BETWEEN 0 AND 100000'),)
    tenant_id: Mapped[str]=mapped_column(ForeignKey('tenants.id'),primary_key=True)
    vehicle_limit: Mapped[int|None]=mapped_column(Integer,nullable=True)

class SensorSeen(Base):
    __tablename__='vehicle_sensor_catalog'
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),primary_key=True)
    key: Mapped[str]=mapped_column(String(180),primary_key=True)
    label: Mapped[str]=mapped_column(String(150))
    unit: Mapped[str]=mapped_column(String(20),default='')
    first_seen: Mapped[datetime]=mapped_column(DateTime)
    last_seen: Mapped[datetime]=mapped_column(DateTime,index=True)

class DashboardPreference(Base):
    __tablename__='user_vehicle_dashboards'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),primary_key=True)
    widgets: Mapped[list]=mapped_column(JSON,default=list)

class VehiclePresentation(Base):
    __tablename__='vehicle_presentations'
    vehicle_id: Mapped[str]=mapped_column(ForeignKey('vehicles.id'),primary_key=True)
    photo: Mapped[bytes|None]=mapped_column(LargeBinary,nullable=True)
    photo_version: Mapped[str|None]=mapped_column(String(36),nullable=True)
    settings: Mapped[dict]=mapped_column(JSON,default=dict)

class TenantRegional(Base):
    __tablename__='tenant_regional_settings'
    tenant_id: Mapped[str]=mapped_column(ForeignKey('tenants.id'),primary_key=True)
    country: Mapped[str]=mapped_column(String(2),default='DE')
    locale: Mapped[str]=mapped_column(String(20),default='de-DE')
    timezone: Mapped[str]=mapped_column(String(80),default='Europe/Berlin')

email_index=Index('uq_users_email_canonical',func.lower(func.trim(User.email)),unique=True)

class CentralState(Base):
    __tablename__='central_states'
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),primary_key=True)
    vehicle_id:Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    state:Mapped[str]=mapped_column(String(12),default='inactive')
    created_at:Mapped[datetime]=mapped_column(DateTime,default=now)
    contacted_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    revision:Mapped[int]=mapped_column(Integer,default=1)
    applied_revision:Mapped[int]=mapped_column(Integer,default=0)
    capabilities:Mapped[list]=mapped_column(JSON,default=list)
    capability_firmware:Mapped[str]=mapped_column(String(30),default='')
    config_error:Mapped[str]=mapped_column(String(200),default='')
    desired_config:Mapped[str]=mapped_column(Text,default='')
    __table_args__=(CheckConstraint("state IN ('active','inactive','archived')"),)

Index('uq_active_central_vehicle',CentralState.vehicle_id,unique=True,sqlite_where=CentralState.state=='active',postgresql_where=CentralState.state=='active')

class CentralInterval(Base):
    __tablename__='central_intervals'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),index=True)
    start:Mapped[datetime]=mapped_column(DateTime)
    end:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)

class CentralEvent(Base):
    __tablename__='central_events'
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),primary_key=True)
    event_id:Mapped[str]=mapped_column(String(100),primary_key=True)
    fingerprint:Mapped[str]=mapped_column(String(64))
    received_at:Mapped[datetime]=mapped_column(DateTime,default=now,index=True)
    measured_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    outcome:Mapped[str]=mapped_column(String(20))
    reason:Mapped[str]=mapped_column(String(100),default='')
    payload:Mapped[dict|None]=mapped_column(JSON(none_as_null=True),nullable=True)

class SettingsBackup(Base):
    __tablename__='central_settings_backups'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),index=True)
    tenant_id:Mapped[str]=mapped_column(ForeignKey('tenants.id'),index=True)
    job_id:Mapped[str|None]=mapped_column(String(36),nullable=True,unique=True)
    created_at:Mapped[datetime]=mapped_column(DateTime,default=now,index=True)
    firmware:Mapped[str]=mapped_column(String(30))
    sealed:Mapped[str]=mapped_column(Text)

class CentralJobRequest(Base):
    __tablename__='central_job_requests'
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),primary_key=True)
    request_id:Mapped[str]=mapped_column(String(80),primary_key=True)
    job_id:Mapped[str]=mapped_column(ForeignKey('jobs.id'))
    fingerprint:Mapped[str]=mapped_column(String(64))

class CentralConfigChange(Base):
    __tablename__='central_config_changes'
    device_id:Mapped[str]=mapped_column(ForeignKey('devices.id'),primary_key=True)
    change_id:Mapped[str]=mapped_column(String(80),primary_key=True)
    base_revision:Mapped[int]=mapped_column(Integer)
    fingerprint:Mapped[str]=mapped_column(String(64))
    sealed:Mapped[str]=mapped_column(Text)
    state:Mapped[str]=mapped_column(String(20),default='conflict')
    result_revision:Mapped[int|None]=mapped_column(Integer,nullable=True)
    sealed_result:Mapped[str]=mapped_column(Text,default='')
    created_at:Mapped[datetime]=mapped_column(DateTime,default=now,index=True)

class TelemetryVehicle(Base):
    __tablename__='telemetry_vehicles'
    vehicle_id:Mapped[str]=mapped_column(ForeignKey('vehicles.id'),primary_key=True)

class TelemetryConnection(Base):
    __tablename__='telemetry_connections'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    vehicle_id:Mapped[str]=mapped_column(ForeignKey('vehicles.id'),index=True)
    name:Mapped[str]=mapped_column(String(100))
    template:Mapped[str]=mapped_column(String(30),default='gps-server')
    imei:Mapped[str]=mapped_column(String(15))
    endpoint:Mapped[str]=mapped_column(String(300))
    secret:Mapped[str]=mapped_column(Text,default='')
    legacy:Mapped[bool]=mapped_column(Boolean,default=False)
    tracking:Mapped[bool]=mapped_column(Boolean,default=False)
    revision:Mapped[int]=mapped_column(Integer,default=1)
    mapping:Mapped[dict]=mapped_column(JSON,default=dict)
    created_at:Mapped[datetime]=mapped_column(DateTime,default=now)
    checked_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    primary:Mapped[bool]=mapped_column(Boolean,default=False)
    __table_args__=(CheckConstraint("template='gps-server'"),)
Index('uq_telemetry_tracking',TelemetryConnection.vehicle_id,unique=True,sqlite_where=TelemetryConnection.tracking==True,postgresql_where=TelemetryConnection.tracking==True)
Index('uq_telemetry_primary',TelemetryConnection.vehicle_id,unique=True,sqlite_where=TelemetryConnection.primary==True,postgresql_where=TelemetryConnection.primary==True)

class TelemetryInterval(Base):
    __tablename__='telemetry_intervals'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    connection_id:Mapped[str]=mapped_column(ForeignKey('telemetry_connections.id'),index=True)
    start:Mapped[datetime]=mapped_column(DateTime)
    end:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)

class TelemetryOrigin(Base):
    __tablename__='telemetry_origins'
    kind:Mapped[str]=mapped_column(String(10),primary_key=True)
    record_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    connection_id:Mapped[str]=mapped_column(ForeignKey('telemetry_connections.id'),index=True)
    __table_args__=(CheckConstraint("kind IN ('track','sensor')"),)

class TelemetryDay(Base):
    __tablename__='telemetry_days'
    connection_id:Mapped[str]=mapped_column(ForeignKey('telemetry_connections.id'),primary_key=True)
    day:Mapped[datetime]=mapped_column(DateTime,primary_key=True)
    synced_at:Mapped[datetime]=mapped_column(DateTime,default=now)
    row_count:Mapped[int]=mapped_column(Integer,default=0)

class DashboardBaseline(Base):
    __tablename__='dashboard_baselines'
    vehicle_id:Mapped[str]=mapped_column(ForeignKey('vehicles.id'),primary_key=True)
    widgets:Mapped[list]=mapped_column(JSON,default=list)

def database(url):
    engine = create_engine(url, connect_args={'check_same_thread': False} if url.startswith('sqlite') else {}, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        if not conn.scalar(select(SchemaRevision.version).where(SchemaRevision.version=='account-email-v1')):
            rows=conn.execute(select(User.id,User.email)).all();canonical=[email.strip().lower() for _,email in rows]
            if len(set(canonical))!=len(canonical):raise RuntimeError('Doppelte E-Mail-Adressen vor der Kontenmigration klären.')
            for (identifier,email),normalized in zip(rows,canonical):
                if email!=normalized:conn.execute(update(User).where(User.id==identifier).values(email=normalized))
            conn.execute(CreateIndex(email_index,if_not_exists=True))
            conn.execute(insert(SchemaRevision).values(version='account-email-v1'))
    return engine, sessionmaker(engine, expire_on_commit=False)
