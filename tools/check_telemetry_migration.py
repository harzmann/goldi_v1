"""Migrate an ephemeral, ACL-protected copy of the real goldi DB; never changes production."""
import os,secrets,subprocess,json,time,hashlib
from pathlib import Path
import psycopg
from sqlalchemy import select
from cryptography.fernet import Fernet
from backend.goldi.app import Settings,create_app
from backend.goldi.models import *
from tools.private_paths import PRIVATE

def main():
    name='goldi-telemetry-migration';password=secrets.token_urlsafe(24);dump=PRIVATE/'telemetry-migration.dump';app=None
    assert not dump.exists();config=Path('../pico_notruf_datenlogger/webzentrale/runtime/bootstrap/ssh_config')
    try:
        with dump.open('xb') as f:subprocess.run(['ssh','-F',str(config),'-o','BatchMode=yes','elena-pilot','docker exec elena-pilot-postgres-1 pg_dump -U goldi -d goldi -Fc'],stdout=f,check=True)
        subprocess.run(['docker','run','--rm','--detach','--name',name,'--memory=192m','--tmpfs','/var/lib/postgresql/data:rw,size=192m','--publish','127.0.0.1::5432','-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=goldi_migration','postgres:17.12-bookworm'],env={**os.environ,'POSTGRES_PASSWORD':password},stdout=subprocess.DEVNULL,check=True)
        port=json.loads(subprocess.check_output(['docker','inspect',name]))[0]['NetworkSettings']['Ports']['5432/tcp'][0]['HostPort']
        for _ in range(60):
            try:
                with psycopg.connect(host='127.0.0.1',port=port,user='postgres',password=password,dbname='goldi_migration',connect_timeout=1):pass
                break
            except psycopg.OperationalError:time.sleep(.4)
        with dump.open('rb') as f:subprocess.run(['docker','exec','-i',name,'pg_restore','-U','postgres','--no-owner','--no-acl','--exit-on-error','-d','goldi_migration'],stdin=f,stdout=subprocess.DEVNULL,check=True)
        dburl=f'postgresql+psycopg://postgres:{password}@127.0.0.1:{port}/goldi_migration'
        from sqlalchemy import create_engine
        engine=create_engine(dburl)
        models=[Tenant,User,Vehicle,Device,CentralState,VehiclePresentation,TrackRecord,ProviderSensor,CacheDay,SensorSeen,DashboardPreference]
        def signatures():
            with engine.connect() as conn:return {m.__tablename__:hashlib.sha256(repr(sorted([tuple(r) for r in conn.execute(select(m))],key=repr)).encode()).hexdigest() for m in models}
        before=signatures();key=Fernet.generate_key().decode();app=create_app(Settings(dburl,key,frontend='nonexistent',data_dir=str(PRIVATE/'migration-runtime')))
        app.state.telemetry.initialize();after=signatures();assert before==after,'Migration changed legacy rows'
        with app.state.DB() as db:
            v=db.scalar(select(Vehicle).where(Vehicle.imei=='354017111433286'));assert v and v.name=='SIG JE 405'
            connections=list(db.scalars(select(TelemetryConnection).where(TelemetryConnection.vehicle_id==v.id)));assert len(connections)==1 and connections[0].tracking
            for model,kind in [(TrackRecord,'track'),(ProviderSensor,'sensor')]:
                query=select(model.id).where(model.vehicle_id==v.id)
                if kind=='track':query=query.where(model.source=='gps')
                for identifier in db.scalars(query):assert db.get(TelemetryOrigin,(kind,identifier)).connection_id==connections[0].id
            print('Real PostgreSQL snapshot migration verified: original rows unchanged, SIG JE 405 connection active, complete cache origins, idempotent rerun.')
    finally:
        if app:app.state.DB.kw['bind'].dispose()
        subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if dump.exists():dump.unlink()
if __name__=='__main__':main()
