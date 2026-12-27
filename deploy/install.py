"""Run as host root after uploading the locally built image and private inputs.
Only goldi resources and one explicit nginx location are created.
"""
import json,os,pwd,secrets,subprocess,pathlib,shutil,time,urllib.request
from urllib.parse import quote
ROOT=pathlib.Path('/opt/goldi');STAGE=pathlib.Path('/home/elena/goldi-stage')
def run(args,**kw):return subprocess.run(args,check=True,**kw)
if os.geteuid()!=0:raise SystemExit('Host administration required')
try:user=pwd.getpwnam('goldi')
except KeyError:
    run(['useradd','--system','--user-group','--home-dir','/opt/goldi','--shell','/usr/sbin/nologin','goldi']);user=pwd.getpwnam('goldi')
for path in [ROOT,ROOT/'data',ROOT/'secrets',ROOT/'backups']:
    path.mkdir(parents=True,exist_ok=True);os.chown(path,user.pw_uid,user.pw_gid);path.chmod(0o700)
if (ROOT/'secrets/app.env').exists():raise SystemExit('Existing goldi installation: use documented update procedure; secrets not replaced')
password=secrets.token_urlsafe(32)
sql=f"CREATE ROLE goldi LOGIN PASSWORD '{password}' NOSUPERUSER NOCREATEDB NOCREATEROLE;\nCREATE DATABASE goldi OWNER goldi;\n"
run(['docker','exec','-i','elena-pilot-postgres-1','psql','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1'],input=sql,text=True,stdout=subprocess.DEVNULL)
from base64 import urlsafe_b64encode
secret=urlsafe_b64encode(secrets.token_bytes(32)).decode()
files={'master.key':secret,'gps.key':(STAGE/'gps.key').read_text().strip(),'database.url':f'postgresql+psycopg://goldi:{quote(password)}@elena-pilot-postgres-1:5432/goldi','ota-public.pem':(STAGE/'ota-public.pem').read_text()}
for name,value in files.items():
    path=ROOT/'secrets'/name;path.write_text(value);path.chmod(0o600);os.chown(path,user.pw_uid,user.pw_gid)
env='''GOLDI_ENV=production
GOLDI_PUBLIC_URL=https://elena.fleeton.info/goldi
GOLDI_DATABASE_URL_FILE=/run/secrets/database.url
GOLDI_SECRET_FILE=/run/secrets/master.key
GPS_SERVER_KEY_FILE=/run/secrets/gps.key
GPS_SERVER_URL=https://oldtimer.fleeton.info
GOLDI_OTA_PUBLIC_KEY_FILE=/run/secrets/ota-public.pem
GOLDI_DATA_DIR=/data
GOLDI_FRONTEND=/app/frontend/dist
'''
envfile=ROOT/'secrets/app.env';envfile.write_text(env);envfile.chmod(0o600)
run(['docker','network','create','goldi-public'],stdout=subprocess.DEVNULL)
common=['--user',f'{user.pw_uid}:{user.pw_gid}','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=100','--memory=256m','--cpus=0.5','--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--env-file',str(envfile),'-v',f'{ROOT}/data:/data','-v',f'{ROOT}/secrets:/run/secrets:ro','--network','elena-pilot_private']
run(['docker','run','--rm',*common,'goldi:0.1.0','python','-m','goldi.cli','bootstrap'])
run(['docker','create','--name','goldi-api','--restart','unless-stopped',*common,'-p','127.0.0.1:8097:8097','--log-opt','max-size=5m','--log-opt','max-file=2','goldi:0.1.0'],stdout=subprocess.DEVNULL)
# The ELENA private network is internal. goldi's second network supplies outbound HTTPS.
run(['docker','network','connect','goldi-public','goldi-api']);run(['docker','start','goldi-api'],stdout=subprocess.DEVNULL)
nginx=pathlib.Path('/etc/nginx/sites-available/elena.fleeton.info');original=nginx.read_text();backup=ROOT/'backups/nginx.before-goldi.conf';backup.write_text(original)
needle='    location = /native103/state {'
if original.count(needle)!=1:raise SystemExit('Unexpected nginx configuration; goldi API running on loopback only')
location='''    # goldi pilot: independent process and Linux user.
    location = /goldi { return 308 /goldi/; }
    location /goldi/ {
        client_max_body_size 4500000;
        proxy_pass http://127.0.0.1:8097/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Connection "";
        proxy_connect_timeout 3s;
        proxy_read_timeout 60s;
    }

'''
nginx.write_text(original.replace(needle,location+needle))
try:run(['nginx','-t']);run(['nginx','-s','reload'])
except Exception:
    nginx.write_text(original);run(['nginx','-t']);raise
print('goldi installed: https://elena.fleeton.info/goldi/; credentials in /opt/goldi/data/initial-access.json')
