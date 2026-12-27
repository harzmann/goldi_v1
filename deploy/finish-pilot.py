"""Install the final tested pilot image and goldi-only backup timer. Host root."""
import pathlib,subprocess,pwd,time,urllib.request,os,argparse,re
parser=argparse.ArgumentParser();parser.add_argument('--image',required=True);args=parser.parse_args()
if not re.fullmatch(r'goldi:[A-Za-z0-9._-]+',args.image):raise SystemExit('Expected a local goldi image tag')
ROOT=pathlib.Path('/opt/goldi');STAGE=pathlib.Path('/home/elena/goldi-stage');user=pwd.getpwnam('goldi');previous='goldi-api-backup-'+str(int(time.time()))
def run(a,**kw):return subprocess.run(a,check=True,**kw)
run(['docker','image','inspect',args.image],stdout=subprocess.DEVNULL)
for name in ('backup.py','maintenance.py','goldi-housekeeping.service','goldi-housekeeping.timer','goldi-cache.service','goldi-cache.timer'):
    (ROOT/'deploy'/name).write_bytes((STAGE/name).read_bytes())
for name in ('goldi-housekeeping.service','goldi-housekeeping.timer','goldi-cache.service','goldi-cache.timer'):
    pathlib.Path('/etc/systemd/system',name).write_bytes((ROOT/'deploy'/name).read_bytes())
run(['systemctl','disable','--now','goldi-backup.timer'])
run(['systemctl','daemon-reload'])
common=['--user',f'{user.pw_uid}:{user.pw_gid}','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=100','--memory=256m','--cpus=0.5','--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--env-file',str(ROOT/'secrets/app.env'),'-v',f'{ROOT}/data:/data','-v',f'{ROOT}/secrets:/run/secrets:ro','--network','elena-pilot_private']
run(['docker','stop','goldi-api'],stdout=subprocess.DEVNULL);run(['docker','rename','goldi-api',previous])
try:
 run(['docker','create','--name','goldi-api','--restart','unless-stopped',*common,'-p','127.0.0.1:8097:8097','--log-opt','max-size=5m','--log-opt','max-file=2',args.image],stdout=subprocess.DEVNULL)
 run(['docker','network','connect','goldi-public','goldi-api']);run(['docker','start','goldi-api'],stdout=subprocess.DEVNULL)
 for attempt in range(20):
  try:
   with urllib.request.urlopen('http://127.0.0.1:8097/api/health',timeout=2) as r:
    if r.status==200:break
  except Exception:time.sleep(1)
 else:raise RuntimeError('goldi startup health failed')
except Exception:
 run(['docker','rm','-f','goldi-api'],stdout=subprocess.DEVNULL);run(['docker','rename',previous,'goldi-api']);run(['docker','start','goldi-api']);raise
run(['systemctl','start','goldi-housekeeping.service'])
run(['systemctl','enable','--now','goldi-housekeeping.timer','goldi-cache.timer'])
print('goldi image healthy; cleanup, verified current backup and UTC timers installed.')
