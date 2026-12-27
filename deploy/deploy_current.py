"""Update the existing goldi host with a verified image; preserve runtime configuration."""
import hashlib,json,os,subprocess,sys,tarfile,time,urllib.request,urllib.error
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
IMAGE=os.environ.get('GOLDI_DEPLOY_IMAGE','goldi:v1-1.0.3-docs')

def run(args,**kw):
    return subprocess.run(args,check=True,**kw)

def main():
    if not IMAGE.startswith('goldi:'):raise SystemExit('Expected a goldi image tag')
    config=os.environ.get('GOLDI_SSH_CONFIG')
    if not config:raise SystemExit('Set GOLDI_SSH_CONFIG to your existing SSH configuration')
    host=os.environ.get('GOLDI_SSH_HOST','elena-pilot')
    ssh=['ssh','-F',config,'-o','BatchMode=yes',host]
    result=json.loads(subprocess.check_output(ssh+['docker inspect goldi-api'],text=True))[0]
    expected=result['Image']
    if not result['Config']['Image'].startswith('goldi:'):raise SystemExit('Unexpected deployment target')
    image_id=subprocess.check_output(['docker','image','inspect',IMAGE,'--format','{{.Id}}'],text=True).strip()
    image=json.loads(subprocess.check_output(['docker','image','inspect',IMAGE]))[0]
    # Docker API versions expose image IDs differently and omit legacy default fields.
    identity={k:image[k] for k in ['Os','Architecture','RootFS']}
    identity['Config']={k:v for k,v in image['Config'].items() if v is not None and v is not False and v!=''}
    # Verify the actual built image, not just its build directory.
    inventory={}
    for folder in ['backend','frontend/dist']:
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix!='.pyc':
                inventory['/app/'+path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    check="import hashlib,json;from pathlib import Path; files="+repr(inventory)+"; assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in files.items()); print(json.dumps({'verified_files':len(files)}))"
    run(['docker','run','--rm',IMAGE,'python','-c',check],stdout=subprocess.DEVNULL)
    stage=Path(os.environ['LOCALAPPDATA'])/'goldi-dev/goldi-v1-deploy'
    stage.mkdir(exist_ok=True)
    archive=stage/'goldi-v1-image.tar'
    if not archive.exists():run(['docker','save','-o',str(archive),IMAGE])
    with tarfile.open(archive) as saved:
        manifest=json.load(saved.extractfile('manifest.json'))[0]
        assert hashlib.sha256(saved.extractfile(manifest['Config']).read()).hexdigest()==image_id.removeprefix('sha256:'),'Stale local transfer archive'
    archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    remote='/home/elena/goldi-v1-deploy'
    run(ssh+[f'mkdir -p {remote} && chmod 700 {remote}'])
    present=subprocess.run(ssh+['sha256sum '+remote+'/image.tar'],capture_output=True,text=True)
    if not present.stdout.startswith(archive_sha+' '):
        run(['scp','-C','-F',config,str(archive),host+':'+remote+'/image.tar'])
    script=r'''
import hashlib,json,os,subprocess,time,urllib.request
from pathlib import Path
def run(args,**kw):
 result=subprocess.run(args,check=False,**kw)
 if result.returncode:raise RuntimeError('Remote command failed: '+args[0]+' '+args[1])
 return result
def inspect(name):return json.loads(subprocess.check_output(['docker','inspect',name]))[0]
stage=Path('/home/elena/goldi-v1-deploy');archive=stage/'image.tar'
assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE_SHA,'Transfer checksum mismatch'
old=inspect('goldi-api');assert old['Image']==EXPECTED,'Production changed during preparation'
assert old['Config']['Image'].startswith('goldi:')
run(['docker','load','-i',str(archive)],stdout=subprocess.DEVNULL)
loaded=inspect(IMAGE)
actual={k:loaded[k] for k in ['Os','Architecture','RootFS']}
actual['Config']={k:v for k,v in loaded['Config'].items() if v is not None and v is not False and v!=''}
assert actual==IDENTITY,'Loaded image layers or runtime configuration differ'
backup=stage/('goldi-before-v1-'+time.strftime('%Y%m%dT%H%M%SZ')+'.dump')
with backup.open('xb') as f:
 os.chmod(backup,0o600)
 run(['docker','exec','elena-pilot-postgres-1','pg_dump','-U','goldi','-d','goldi','-Fc'],stdout=f)
with backup.open('rb') as f:run(['docker','exec','-i','elena-pilot-postgres-1','pg_restore','--list'],stdin=f,stdout=subprocess.DEVNULL)
cfg=old['Config'];hc=old['HostConfig'];networks=list(old['NetworkSettings']['Networks'])
assert networks and hc['ReadonlyRootfs'] and hc['Binds']
rollback='goldi-api-before-v1-'+time.strftime('%Y%m%dT%H%M%SZ')
args=['docker','create','--name','goldi-api','--restart',hc['RestartPolicy']['Name'],'--user',cfg['User'],'--read-only','--pids-limit',str(hc['PidsLimit']),'--memory',str(hc['Memory']),'--cpus',str(hc['NanoCpus']/1e9)]
for value in cfg['Env']:args+=['--env',value]
for value in hc['Binds']:args+=['--volume',value]
for value in hc.get('CapDrop') or []:args+=['--cap-drop',value]
for value in hc.get('SecurityOpt') or []:args+=['--security-opt',value]
for path,value in (hc.get('Tmpfs') or {}).items():args+=['--tmpfs',path+':'+value]
for port,bindings in hc['PortBindings'].items():
 for binding in bindings:args+=['--publish',binding['HostIp']+':'+binding['HostPort']+':'+port]
for name,value in (hc['LogConfig'].get('Config') or {}).items():args+=['--log-opt',name+'='+value]
args+=['--network',networks[0],IMAGE]
run(['docker','stop','goldi-api'],stdout=subprocess.DEVNULL)
run(['docker','rename','goldi-api',rollback])
try:
 run(args,stdout=subprocess.DEVNULL)
 for net in networks[1:]:run(['docker','network','connect',net,'goldi-api'])
 run(['docker','start','goldi-api'],stdout=subprocess.DEVNULL)
 for _ in range(60):
  try:
   with urllib.request.urlopen('http://127.0.0.1:8097/api/health',timeout=2) as r:assert r.status==200
   break
  except Exception:time.sleep(1)
 else:raise RuntimeError('New container did not become healthy')
 run(['docker','exec','goldi-api','python','-c',CHECK],stdout=subprocess.DEVNULL)
except Exception:
 subprocess.run(['docker','rm','-f','goldi-api'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 run(['docker','rename',rollback,'goldi-api']);run(['docker','start','goldi-api'],stdout=subprocess.DEVNULL)
 raise
archive.unlink()
print(json.dumps({'image':IMAGE,'image_id':loaded['Id'],'local_image_config_id':IMAGE_ID,'image_layers_and_config_verified':True,'backup_verified':True,'rollback_container':rollback,'files_verified':len(INVENTORY)}))
'''
    preamble='\n'.join(k+'='+repr(v) for k,v in {'IMAGE':IMAGE,'IMAGE_ID':image_id,'EXPECTED':expected,'ARCHIVE_SHA':archive_sha,'CHECK':check,'INVENTORY':inventory,'IDENTITY':identity}.items())
    deployed=json.loads(subprocess.check_output(ssh+['python3 -'],input=preamble+'\n'+script,text=True))
    base='https://goldi.fleeton.info/'
    # Check every publicly shipped static byte after the proxy and TLS endpoint.
    for path in sorted((ROOT/'frontend/dist').rglob('*')):
        if not path.is_file():continue
        relative=path.relative_to(ROOT/'frontend/dist').as_posix()
        with urllib.request.urlopen(base+relative,timeout=45) as response:
            assert response.read()==path.read_bytes(),relative
    for route in ['api/vehicles','api/admin/audit']:
        try:urllib.request.urlopen(base+route,timeout=20);raise AssertionError('Expected authentication')
        except urllib.error.HTTPError as error:assert error.code==401
    with urllib.request.urlopen('https://elena.fleeton.info/',timeout=20) as response:assert response.status==200
    deployed.update(public_files_verified=True,unauthenticated_api=401,elena_http=200,archive_sha256=archive_sha)
    (ROOT/'docs/deployment.json').write_text(json.dumps(deployed,indent=2)+'\n')
    archive.unlink()
    print(json.dumps(deployed))

if __name__=='__main__':main()
