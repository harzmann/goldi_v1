"""Daily goldi-only PostgreSQL backup; host-root timer, never prints secrets."""
import pathlib,subprocess,datetime,os
root=pathlib.Path('/opt/goldi/backups').resolve()
if root!=pathlib.Path('/opt/goldi/backups'):raise SystemExit('Unexpected backup directory')
root.mkdir(exist_ok=True,mode=0o700)
path=root/('goldi-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.dump')
partial=path.with_suffix('.partial')
verified=False
try:
    with partial.open('xb') as f:
        os.chmod(partial,0o600)
        subprocess.run(['docker','exec','elena-pilot-postgres-1','pg_dump','-U','goldi','-d','goldi','-Fc'],stdout=f,check=True)
        f.flush();os.fsync(f.fileno())
    with partial.open('rb') as f:
        subprocess.run(['docker','exec','-i','elena-pilot-postgres-1','pg_restore','--list'],stdin=f,stdout=subprocess.DEVNULL,check=True)
    partial.replace(path)
    verified=True
finally:
    if partial.exists():partial.unlink()
    # Strict retention also applies on backup failure: no stale dump is retained.
    for pattern in ('goldi-*.dump','goldi-*.partial'):
        for old in root.glob(pattern):
            if old.resolve().parent!=root:raise SystemExit('Unexpected backup path')
            if not verified or old!=path:old.unlink()
print('goldi backup verified; only current cleaned dump retained. Master key must be backed up separately.')
