"""Host-root administrative deployment update; never prints configuration secrets."""
import os,pathlib,subprocess,pwd,json
ROOT=pathlib.Path('/opt/goldi');STAGE=pathlib.Path('/home/elena/goldi-stage');user=pwd.getpwnam('goldi')
def run(args,**kw):return subprocess.run(args,check=True,**kw)
envfile=ROOT/'secrets/app.env';text=envfile.read_text().replace('GOLDI_PUBLIC_URL=https://elena.fleeton.info/goldi','GOLDI_PUBLIC_URL=https://goldi.fleeton.info')
if 'GOLDI_PREVIEW_URL=' not in text:text+='GOLDI_PREVIEW_URL=https://elena.fleeton.info/goldi\n'
envfile.write_text(text);envfile.chmod(0o600)
deploy=ROOT/'deploy';deploy.mkdir(exist_ok=True)
for name in ('goldi-http.conf','goldi-https.conf','activate-domain.sh'):(deploy/name).write_bytes((STAGE/name).read_bytes())
vhost=pathlib.Path('/etc/nginx/sites-available/goldi.fleeton.info')
if not vhost.exists():vhost.write_bytes((deploy/'goldi-http.conf').read_bytes())
link=pathlib.Path('/etc/nginx/sites-enabled/goldi.fleeton.info')
if not link.exists():link.symlink_to(vhost)
run(['nginx','-t']);run(['nginx','-s','reload'])
# Keep the previous image/container for an immediate rollback.
run(['docker','stop','goldi-api'],stdout=subprocess.DEVNULL)
run(['docker','rename','goldi-api','goldi-api-before-domain'])
common=['--user',f'{user.pw_uid}:{user.pw_gid}','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=100','--memory=256m','--cpus=0.5','--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--env-file',str(envfile),'-v',f'{ROOT}/data:/data','-v',f'{ROOT}/secrets:/run/secrets:ro','--network','elena-pilot_private']
try:
 run(['docker','create','--name','goldi-api','--restart','unless-stopped',*common,'-p','127.0.0.1:8097:8097','--log-opt','max-size=5m','--log-opt','max-file=2','goldi:0.1.3'],stdout=subprocess.DEVNULL)
 run(['docker','network','connect','goldi-public','goldi-api']);run(['docker','start','goldi-api'],stdout=subprocess.DEVNULL)
 run(['docker','exec','goldi-api','python','-m','goldi.cli','provision-pilot'])
except Exception:
 run(['docker','rm','-f','goldi-api'],stdout=subprocess.DEVNULL);run(['docker','rename','goldi-api-before-domain','goldi-api']);run(['docker','start','goldi-api']);raise
access=ROOT/'data/initial-access.json';data=json.loads(access.read_text());data['url']='https://goldi.fleeton.info';data['preview_url']='https://elena.fleeton.info/goldi/';access.write_text(json.dumps(data,indent=2));access.chmod(0o600);os.chown(access,user.pw_uid,user.pw_gid)
print('Target domain configured; temporary preview enabled; DNS/TLS activation pending.')
