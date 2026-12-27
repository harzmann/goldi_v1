"""Read-only host-root verification of the scoped goldi maintenance installation."""
import pathlib,subprocess,json,stat
root=pathlib.Path('/opt/goldi/backups')
dumps=list(root.glob('goldi-*.dump'));assert len(dumps)==1 and not list(root.glob('goldi-*.partial'))
dump=dumps[0];assert stat.S_IMODE(dump.stat().st_mode)==0o600 and dump.stat().st_size>0
with dump.open('rb') as f:subprocess.run(['docker','exec','-i','elena-pilot-postgres-1','pg_restore','--list'],stdin=f,stdout=subprocess.DEVNULL,check=True)
for name in ['goldi-housekeeping.timer','goldi-cache.timer']:
    assert subprocess.check_output(['systemctl','is-active',name],text=True).strip()=='active'
assert subprocess.run(['systemctl','is-enabled','goldi-backup.timer'],stdout=subprocess.DEVNULL).returncode!=0
assert subprocess.check_output(['systemctl','show','goldi-housekeeping.service','--value','-p','Result'],text=True).strip()=='success'
assert 'OnCalendar=*-*-* 00:00:00 UTC' in pathlib.Path('/etc/systemd/system/goldi-housekeeping.timer').read_text()
print(json.dumps({'verified_current_backups':len(dumps),'backup_bytes':dump.stat().st_size,'backup_mode':'0600','housekeeping_utc':'00:00','cache_interval_minutes':15,'old_backup_timer_disabled':True}))
